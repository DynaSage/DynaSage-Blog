/* Posts / Pages list and the post editor (Blogger layout). */
'use strict';
const AUTHOR = 'Utsanjan Maity';
const ST_LABEL = { published: 'Published', draft: 'Draft', scheduled: 'Scheduled', hidden: 'Hidden', trash: 'Trash' };
let allLabels = null;
function labelList(idx) {
  if (allLabels) return allLabels;
  const c = {}; idx.forEach(x => (x.l || []).forEach(l => { c[l] = (c[l] || 0) + 1; }));
  allLabels = Object.keys(c).sort((a, b) => c[b] - c[a] || a.localeCompare(b)).map(n => ({ n, c: c[n] }));
  return allLabels;
}
function postUrl(x) { return SITE + x.u; }

/* ====================================================================== list */
async function postsView(kind, keep) {
  if (!keep) { shell(LOADER, { search: true }); window.scrollTo(0, 0); }
  const idx = await loadIndex();
  const all = idx.filter(x => x.k === kind);
  const stats = await loadStats();
  const views = (stats && stats.views) || {};
  const f = view.filter || 'all';
  const cnt = { all: 0, noindex: 0 }; all.forEach(x => { cnt[x.s] = (cnt[x.s] || 0) + 1; if (x.s !== 'trash') cnt.all++; if (x.r === 'noindex' && x.s !== 'trash') cnt.noindex++; });
  let rows = all.filter(x => f === 'all' ? x.s !== 'trash' : f === 'noindex' ? x.r === 'noindex' && x.s !== 'trash' : x.s === f);
  let q = (view.q || '').trim().toLowerCase(), lab = view.label || '';
  const lm = q.match(/label:(?:"([^"]+)"|(\S+))/); if (lm) { lab = lm[1] || lm[2]; q = q.replace(lm[0], '').trim(); }
  if (lab) rows = rows.filter(x => (x.l || []).some(l => l.toLowerCase() === lab.toLowerCase()));
  if (q) rows = rows.filter(x => (x.t + ' ' + (x.l || []).join(' ') + ' ' + x.u).toLowerCase().includes(q));
  const sel = view.sel; // Set of selected files when in "manage" (selection) mode
  const FL = [['all', 'All'], ['published', 'Published'], ['draft', 'Draft'], ['scheduled', 'Scheduled'], ['hidden', 'Hidden'], ['noindex', 'No-index'], ['trash', 'Trash']];
  const head = sel ? `<div class="selbar">
      <button class="ib" id="selAll" title="Select all">${ic(sel.size === 0 ? 'check_box_outline_blank' : sel.size === rows.length ? 'check_box' : 'indeterminate_check_box', 'cb' + (sel.size ? ' on' : ''))}</button>
      <span class="n">${sel.size} of ${rows.length}</span>
      ${f === 'trash' ? `<button class="ib" data-bulk="restore" title="Restore">${ic('refresh')}</button><button class="ib" data-bulk="purge" title="Delete forever">${ic('delete_forever')}</button>`
        : `<button class="ib" data-bulk="publish" title="Publish">${ic('send')}</button><button class="ib" data-bulk="draft" title="Revert to draft">${ic('cancel_schedule_send')}</button>
      <button class="ib" data-bulk="label" title="Label">${ic('label')}</button><button class="ib" data-bulk="trash" title="Delete">${ic('delete')}</button>
      <button class="ib" id="selMore" title="More actions">${ic('more_vert')}</button>`}
      <span class="grow" style="flex:1"></span><button class="mbtn" id="selCancel">Cancel</button></div>`
    : `<div class="phead"><div class="pfilter" id="pfilter"><span>${FL.find(x => x[0] === f)[1]} (${f === 'all' ? cnt.all : cnt[f] || 0})</span>${ic('arrow_drop_down')}</div>
      ${lab ? `<span class="chipf" id="labChip" title="Clear label filter">${ic('label')}<span>${esc(lab)}</span>${ic('close')}</span>` : ''}
      <span class="grow"></span>${kind === 'post' ? `<button class="ib lblbtn" id="labBtn" title="Filter by label">${ic('label')}</button>` : ''}<button class="mbtn" id="manage">Manage</button></div>`;
  const N = view.shown || 50;
  const rowHTML = x => {
    const on = sel && sel.has(x.f);
    const st = x.s === 'draft' ? '<span class="dr">Draft</span>' : x.s === 'scheduled' ? '<span class="sc">Scheduled</span>' : x.s === 'hidden' ? '<span class="hd">Hidden</span>' : esc(ST_LABEL[x.s]);
    const acts = x.s === 'trash' ? [['restore', 'refresh', 'Restore'], ['purge', 'delete_forever', 'Delete forever']]
      : [x.s === 'draft' || x.s === 'hidden' ? ['publish', 'send', 'Publish'] : ['draft', 'cancel_schedule_send', 'Revert to draft'],
        kind === 'post' ? ['label', 'label', 'Label'] : null, x.s === 'draft' ? ['purge', 'delete_forever', 'Delete'] : ['trash', 'delete', 'Delete'],
        ['preview', 'remove_red_eye', x.s === 'published' ? 'View' : 'Preview']].filter(Boolean);
    const v = views[x.u] || 0;
    const lbls = (x.l || []).slice(0, 3).map(l => `<i>${esc(l)}</i>`).join(', ') + ((x.l || []).length > 3 ? ` +${x.l.length - 3}` : '');
    return `<div class="prow${on ? ' on' : ''}" data-f="${esc(x.f)}">
      <span class="cbw" data-cb="1">${ic(on ? 'check_box' : 'check_box_outline_blank', 'cb' + (on ? ' on' : ''))}</span>
      ${x.i ? `<div class="thumb" style="background-image:url('${esc(x.i).replace(/'/g, '%27')}')"></div>` : `<div class="thumb letter">${esc(((x.t || 'Untitled').trim()[0] || 'U').toUpperCase())}</div>`}
      <div class="body"><div class="t${x.t ? '' : ' untitled'}">${esc(x.t || '(Untitled)')}</div><div class="st">${st}${x.r === 'noindex' && x.s === 'published' ? ' · no-index' : ''} • ${esc(shortDate(x.d))}${lbls ? ` • <span class="lbls">${lbls}</span>` : ''}${x.a ? '<span class="auto">Automated</span>' : ''}</div></div>
      <div class="side">
        <div class="au">${esc(AUTHOR)}<span class="avatar">${me && me.avatar_url ? `<img src="${esc(me.avatar_url)}" alt="">` : esc(AUTHOR[0])}</span></div>
        <div class="acts">${acts.map(a => `<button class="ib" data-act="${a[0]}" title="${a[2]}">${ic(a[1])}</button>`).join('')}<span class="avatar">${me && me.avatar_url ? `<img src="${esc(me.avatar_url)}" alt="">` : esc(AUTHOR[0])}</span></div>
        <div class="nums">${x.s === 'published' ? `<button class="ib" data-act="share" title="Share">${ic('share')}</button>` : ''}<span class="n" data-go="comments">${x.c || 0}</span>${ic('chat_bubble')}<span class="n" data-go="stats">${v}</span>${ic('bar_chart')}</div>
      </div></div>`;
  };
  if (keep) $('#main').classList.add('still'); // in-place updates (search, scrolling, actions) don't replay the entrance
  $('#main').innerHTML = `<div class="plist${sel ? ' sel' : ''}">${head}<div id="rows">${rows.slice(0, N).map(rowHTML).join('') || `<div class="empty">${q || lab ? 'No matching ' + kind + 's.' : f === 'trash' ? 'Trash is empty.' : 'No ' + kind + 's yet.'}</div>`}</div>
    ${rows.length > N ? '<div class="more">Loading more…</div>' : ''}</div>`;
  // infinite scroll like Blogger
  window.onscroll = () => {
    if (rows.length > (view.shown || 50) && innerHeight + scrollY > document.body.scrollHeight - 600) { view.shown = (view.shown || 50) + 50; postsView(kind, true); }
  };
  const rerender = () => postsView(kind, true);
  if ($('#pfilter')) $('#pfilter').onclick = e => menu(e.currentTarget, FL.map(x => ({ label: `${x[1]} (${x[0] === 'all' ? cnt.all : cnt[x[0]] || 0})`, value: x[0], on: x[0] === f })),
    v => { view.filter = v; view.shown = 50; rerender(); }, { over: true, width: 196 });
  if ($('#labChip')) $('#labChip').onclick = () => { view.label = ''; view.q = (view.q || '').replace(/label:(?:"[^"]+"|\S+)/, '').trim(); if ($('#gsearch')) $('#gsearch').value = view.q; rerender(); };
  if ($('#labBtn')) $('#labBtn').onclick = async () => { const l = await pickLabel(idx); if (l) { view.label = l; view.shown = 50; rerender(); } };
  if ($('#manage')) $('#manage').onclick = () => { view.sel = new Set(); rerender(); };
  if ($('#selCancel')) $('#selCancel').onclick = () => { view.sel = null; rerender(); };
  if ($('#selAll')) $('#selAll').onclick = () => { if (sel.size === rows.length) sel.clear(); else rows.forEach(x => sel.add(x.f)); rerender(); };
  $$('[data-bulk]').forEach(b => b.onclick = () => { if (!sel.size) return snack('Select one or more ' + kind + 's first.'); postAction(b.dataset.bulk, [...sel], kind); });
  if ($('#selMore')) $('#selMore').onclick = e => menu(e.currentTarget, [{ label: 'Hide from blog', icon: 'visibility_off', value: 'hide' }, { label: 'Publish with no-index', icon: 'search_off', value: 'noindex' }, { label: 'Publish and index', icon: 'search', value: 'index' }],
    v => { if (!sel.size) return snack('Select one or more ' + kind + 's first.'); postAction(v, [...sel], kind); }, { width: 250 });
  $$('.prow').forEach(r => r.onclick = e => {
    const fpath = r.dataset.f, x = all.find(i => i.f === fpath);
    const a = e.target.closest('[data-act]'), cb = e.target.closest('[data-cb]'), go = e.target.closest('[data-go]');
    if (cb || (sel && !a)) { view.sel = view.sel || new Set(); view.sel.has(fpath) ? view.sel.delete(fpath) : view.sel.add(fpath); return rerender(); }
    if (go) { location.hash = go.dataset.go; return; }
    if (a) {
      e.stopPropagation();
      if (a.dataset.act === 'share') return shareMenu(a, x);
      if (a.dataset.act === 'preview') return x.s === 'published' ? window.open(postUrl(x), '_blank') : previewFile(fpath);
      return postAction(a.dataset.act, [fpath], kind);
    }
    location.hash = 'edit/' + encodeURIComponent(fpath);
  });
}
function shareMenu(anchor, x) {
  const u = postUrl(x), t = encodeURIComponent(x.t);
  menu(anchor, [{ label: 'Copy link', icon: 'link', value: 'copy' }, { label: 'Facebook', value: 'fb' }, { label: 'X (Twitter)', value: 'tw' }, { label: 'Pinterest', value: 'pi' }, { label: 'Email', value: 'em' }], v => {
    if (v === 'copy') { navigator.clipboard.writeText(u).then(() => snack('Link copied')); return; }
    window.open({ fb: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(u)}`, tw: `https://twitter.com/intent/tweet?url=${encodeURIComponent(u)}&text=${t}`,
      pi: `https://pinterest.com/pin/create/button/?url=${encodeURIComponent(u)}&description=${t}`, em: `mailto:?subject=${t}&body=${encodeURIComponent(u)}` }[v], '_blank');
  }, { alignRight: true });
}
async function pickLabel(idx) {
  const labels = labelList(idx);
  let chosen = null;
  const r = await dialog({ title: 'Filter by label', body: `${mfHTML('lfq', 'Search labels', '')}<div class="sugg" id="lfl" style="max-height:50vh"></div>`, actions: [{ label: 'Cancel', value: null }],
    onOpen: sc => {
      const draw = () => { const qq = $('#lfq', sc).value.toLowerCase(); $('#lfl', sc).innerHTML = labels.filter(l => l.n.toLowerCase().includes(qq)).slice(0, 200).map(l => `<div data-l="${esc(l.n)}">${esc(l.n)} <span style="color:var(--muted)">(${l.c})</span></div>`).join('') || '<div class="none">No matching labels</div>'; };
      $('#lfq', sc).oninput = draw; draw(); wireFields(sc);
      $('#lfl', sc).onclick = e => { const d = e.target.closest('[data-l]'); if (d) { chosen = d.dataset.l; sc.querySelector('[data-a]').click(); } };
    } });
  return chosen || r;
}
/* label dialog (Blogger: "Separate labels by commas", suggestions, CANCEL / APPLY) */
async function labelDialog(initial, idx) {
  const labels = labelList(idx).map(l => l.n);
  let val = initial || '';
  const ok = await dialog({ body: `${mfHTML('ldl', 'Separate labels by commas', val)}<div class="sugg" id="lds"></div>`, actions: [{ label: 'Cancel', value: false }, { label: 'Apply', value: true, acc: true }],
    onOpen: sc => {
      const inp = $('#ldl', sc);
      const draw = () => {
        const parts = inp.value.split(','), cur = parts[parts.length - 1].trim().toLowerCase();
        const have = new Set(parts.map(s => s.trim().toLowerCase()));
        const m = cur ? labels.filter(l => l.toLowerCase().includes(cur) && !have.has(l.toLowerCase())).slice(0, 8) : [];
        $('#lds', sc).innerHTML = m.map(l => `<div data-l="${esc(l)}">${esc(l)}</div>`).join('') || '<div class="none">No matching suggestions</div>';
      };
      inp.oninput = () => { val = inp.value; draw(); }; draw(); wireFields(sc);
      $('#lds', sc).onclick = e => { const d = e.target.closest('[data-l]'); if (!d) return; const parts = inp.value.split(','); parts[parts.length - 1] = ' ' + d.dataset.l; inp.value = parts.join(',').replace(/^\s+/, '') + ', '; val = inp.value; inp.focus(); draw(); };
    } });
  return ok ? sortLabels(val.split(',')) : null;
}
/* Apply an action to posts/pages; one commit for all of them */
async function postAction(act, files, kind) {
  const idx = await loadIndex();
  const items = files.map(f => idx.find(x => x.f === f)).filter(Boolean);
  const n = items.length, what = n === 1 ? `this ${kind}` : `${n} ${kind}s`;
  let labels = null;
  if (act === 'label') { labels = await labelDialog(n === 1 ? (items[0].l || []).join(', ') : '', idx); if (!labels) return; }
  else if (act === 'publish' && !await confirmBox(`Publish ${what}?`, 'Publish')) return;
  else if (act === 'draft' && !await confirmBox(`Revert ${what} to draft? ${n === 1 ? 'It' : 'They'} will no longer appear on your blog.`, 'Revert')) return;
  else if (act === 'trash' && !await confirmBox(`Move ${what} to trash?`, 'Move to trash')) return;
  else if (act === 'hide' && !await confirmBox(`Hide ${what} from the blog? ${n === 1 ? 'It stays' : 'They stay'} in the admin and can be published again any time.`, 'Hide')) return;
  else if (act === 'noindex' && !await confirmBox(`Publish ${what} with no-index (kept off search engines)?`, 'Confirm')) return;
  else if (act === 'index' && !await confirmBox(`Publish ${what} and let search engines index ${n === 1 ? 'it' : 'them'}?`, 'Confirm')) return;
  if (act === 'trash-now') act = 'trash';
  else if (act === 'purge' && !await confirmBox(`Delete ${what} forever? This can't be undone.`, 'Delete')) return;
  snack(n > 1 ? `Working on ${n} ${kind}s…` : 'Saving…', 0);
  const changes = [];
  try {
    for (const it of items) {
      if (act === 'purge') { changes.push({ path: it.f, delete: true }); continue; }
      const file = await getFile(it.f); if (!file) continue;
      const d = parseDoc(file.text), fm = d.fm;
      if (act === 'publish') setRelease(fm, fm.release === 'noindex' ? 'noindex' : 'published');
      else if (act === 'draft') { setRelease(fm, fm.release === 'noindex' ? 'noindex' : 'published'); fm.draft = true; }
      else if (act === 'trash') setTrashed(fm, true);
      else if (act === 'restore') setTrashed(fm, false);
      else if (act === 'label') fm.labels = n === 1 ? labels : sortLabels((fm.labels || []).concat(labels));
      else if (act === 'hide') setRelease(fm, 'hidden');
      else if (act === 'noindex' || act === 'index') setRelease(fm, act === 'noindex' ? 'noindex' : 'published');
      changes.push({ path: it.f, text: dumpDoc(fm, d.body, d.order) });
    }
    const verb = { publish: 'Publish', draft: 'Revert to draft', trash: 'Move to trash', restore: 'Restore', purge: 'Delete', label: 'Set labels on', hide: 'Hide', noindex: 'No-index', index: 'Index' }[act];
    await commit(changes, `${verb} ${n} ${kind}${n > 1 ? 's' : ''}: ${items.slice(0, 5).map(x => '"' + (x.t || x.f) + '"').join(', ')}${n > 5 ? '…' : ''}`);
    for (const it of items) {
      if (act === 'purge') { setPending(it.f, null); continue; }
      const ns = act === 'publish' ? (new Date(it.d) > new Date() ? 'scheduled' : 'published') : act === 'draft' ? 'draft' : act === 'trash' ? 'trash'
        : act === 'restore' ? (it.s === 'trash' ? 'draft' : it.s) : act === 'hide' ? 'hidden' : (act === 'noindex' || act === 'index') ? (new Date(it.d) > new Date() ? 'scheduled' : 'published') : it.s;
      const p = Object.assign({}, it, { s: ns }); if (act === 'hide') p.r = 'hidden'; if (act === 'noindex') p.r = 'noindex'; if (act === 'index') p.r = 'published'; if (act === 'label') p.l = n === 1 ? labels : sortLabels((it.l || []).concat(labels));
      setPending(it.f, p);
    }
    index = null; allLabels = null; view.sel = view.sel ? new Set() : null;
    snack({ publish: n > 1 ? 'Posts published' : `${kind === 'page' ? 'Page' : 'Post'} published`, draft: 'Reverted to draft', trash: n > 1 ? `${n} ${kind}s moved to trash` : 'Moved to trash',
      restore: 'Restored', purge: 'Deleted', label: 'Labels updated', hide: 'Hidden from the blog', noindex: 'Set to no-index', index: 'Published and indexed' }[act]);
    postsView(kind, true);
  } catch (e) { snack('Could not save: ' + e.message, 8000); }
}
async function previewFile(f) {
  const file = await getFile(f); if (!file) return;
  const d = parseDoc(file.text); openPreview(d.fm.title, d.body);
}
function openPreview(title, body) {
  const w = window.open('', '_blank');
  w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>Preview: ${esc(title)}</title><link rel="stylesheet" href="/css/skin.css"><style>body{padding:24px 16px;max-width:780px;margin:auto}</style></head><body class="dark-mode"><div class="post-content"><h1 class="post-title">${esc(title)}</h1><div class="post-body entry-content">${body}</div></div></body></html>`);
  w.document.close();
}

/* ====================================================================== editor */
const FONTS = [['Arial', 'Sans Serif'], ['Georgia, serif', 'Serif'], ['"Courier New", monospace', 'Monospace'], ['Georgia', 'Georgia'], ['Helvetica', 'Helvetica'], ['Times New Roman', 'Times'], ['Trebuchet MS', 'Trebuchet'], ['Verdana', 'Verdana']];
const SIZES = [['x-small', 'Smallest', 1], ['small', 'Small', 2], ['medium', 'Normal', 3], ['large', 'Large', 4], ['x-large', 'Largest', 5]];
const BLOCKS = [['h2', 'Heading'], ['h3', 'Subheading'], ['h4', 'Minor heading'], ['p', 'Paragraph'], ['div', 'Normal']];
const COLORS = ['#000000', '#444444', '#666666', '#999999', '#cccccc', '#eeeeee', '#f3f3f3', '#ffffff', '#ff0000', '#ff9900', '#ffff00', '#00ff00', '#00ffff', '#0000ff', '#9900ff', '#ff00ff', '#1abc9c', '#00cc99', '#e06666', '#f6b26b', '#ffd966', '#93c47d', '#76a5af', '#6fa8dc'];
const EMOJI = '😀 😁 😂 🤣 😊 😍 😘 😎 🤔 😐 😴 😢 😭 😡 👍 👎 👏 🙏 💪 🔥 ✨ 🎉 ❤️ 💔 ⭐ ✅ ❌ ⚡ 📱 💻 🖥️ 🎮 📷 🎵 📌 🔗 📢 🚀 💡 🔒'.split(' ');
const toCompose = html => html.replace(/<a name=["']more["']><\/a>|<!--more-->/g, '<div class="jump" contenteditable="false"></div>');
const fromCompose = html => html.replace(/<div class="jump" contenteditable="false"><\/div>/g, '<a name="more"></a>');

async function editView(f) {
  shell(LOADER, { editor: true, back: () => { location.hash = view.name; } });
  const isNew = f === 'new' || f === 'newpage';
  const kind = f === 'newpage' || /^content\/p\//.test(f) ? 'page' : 'post';
  const settings = await loadSettings().catch(() => ({}));
  let doc = { fm: { title: '', labels: [], author: AUTHOR, comments: true, comment_count: 0, release: 'published', draft: true, description: '' }, order: null, body: isNew && kind === 'post' && settings.postTemplate ? settings.postTemplate : '' };
  if (!isNew) { const file = await getFile(f); if (!file) return shell('<div class="empty">This post was not found.</div>', { editor: true, back: () => { location.hash = view.name; } }); doc = parseDoc(file.text); }
  const fm = doc.fm;
  const status = fm.trashed ? 'trash' : fm.draft ? 'draft' : fm.release === 'hidden' ? 'hidden' : (new Date(fm.date) > new Date() ? 'scheduled' : 'published');
  const live = status === 'published' || status === 'scheduled';
  const idx = await loadIndex();
  const st = { mode: 'compose', dateMode: isNew || status === 'draft' ? (fm.date && !isNew ? 'set' : 'auto') : 'set', plink: fm.url && !isNew ? 'custom' : 'auto', open: { labels: true } };
  const back = async () => { leaveGuard = null; await leave(); };
  shell(`<div class="ed" id="ed">
    <div class="ed-top">
      <div class="ed-title"><label for="etitle">Title</label><input id="etitle" value="${esc(fm.title)}" autocomplete="off"></div>
      <div class="ed-btns">
        <button class="ib" id="psToggle" title="Post settings" style="display:none">${ic('settings')}</button>
        <div class="obtn"><span id="prevBtn">${ic('remove_red_eye')}Preview</span><span class="dd" id="prevDd">${ic('arrow_drop_down')}</span></div>
        <button class="fbtn" id="pubBtn">${ic('send')}<span id="pubLbl">${live ? 'Update' : 'Publish'}</span></button>
      </div>
    </div>
    <div class="ed-row">
      <div class="ed-left">
        <div class="etb" id="etb"></div>
        <div class="findbar" id="findbar" hidden><input id="fq" placeholder="Find"><input id="fr" placeholder="Replace with" hidden><button class="tbtn" id="fnext">Next</button><button class="tbtn" id="frep" hidden>Replace</button><button class="tbtn" id="frall" hidden>Replace all</button><button class="ib" id="fclose">${ic('close')}</button></div>
        <div class="ed-scroll" id="escroll">
          <div class="compose" id="compose" contenteditable="true" spellcheck="true"></div>
          <div class="code" id="code" hidden><div class="hl" id="hl"></div><textarea id="htmlbox" spellcheck="false" autocapitalize="off" autocomplete="off"></textarea></div>
        </div>
        <input type="file" id="imgfile" accept="image/*" hidden>
      </div>
      <div class="ps" id="ps"></div>
    </div></div>`, { editor: true, back });
  if (innerWidth <= 1024) { $('#psToggle').style.display = ''; $('#psToggle').onclick = () => $('#ed').classList.toggle('ps-open'); }
  const compose = $('#compose'), htmlbox = $('#htmlbox'), hl = $('#hl');
  compose.innerHTML = toCompose(doc.body); htmlbox.value = doc.body;
  try { document.execCommand('styleWithCSS', false, true); document.execCommand('defaultParagraphSeparator', false, 'div'); } catch (e) {}
  // The post's HTML is kept byte-for-byte until the body is actually edited in Compose view
  // (the browser normalises markup it renders, e.g. <br /> -> <br>).
  let cleanHTML = doc.body, composeEdited = false;
  compose.addEventListener('input', () => { composeEdited = true; });
  const body = () => st.mode === 'compose' ? (composeEdited ? fromCompose(compose.innerHTML) : cleanHTML) : htmlbox.value;
  const original = JSON.stringify([fm.title, doc.body]);
  const dirty = () => JSON.stringify([$('#etitle').value, body()]) !== original || st.metaDirty;

  /* ---------- HTML view: highlighted code with line numbers ---------- */
  const renderHL = () => {
    const lines = [''], cur = () => lines.length - 1;
    for (const [cls, text] of hlTokens(htmlbox.value)) {
      const parts = text.split('\n');
      parts.forEach((p, i) => { if (i) lines.push(''); if (p) lines[cur()] += cls ? `<span class="${cls}">${esc(p)}</span>` : esc(p); });
    }
    hl.innerHTML = lines.map((l, i) => `<div class="l" data-n="${i + 1}">${l || '​'}</div>`).join('');
  };
  let hlRaf = 0; htmlbox.addEventListener('input', () => { cancelAnimationFrame(hlRaf); hlRaf = requestAnimationFrame(renderHL); });
  htmlbox.addEventListener('keydown', e => { if (e.key === 'Tab') { e.preventDefault(); document.execCommand('insertText', false, '  '); } });
  const setMode = m => {
    if (m === st.mode) return;
    if (m === 'html') { htmlbox.value = body(); compose.hidden = true; $('#code').hidden = false; renderHL(); }
    else { cleanHTML = htmlbox.value; composeEdited = false; compose.innerHTML = toCompose(htmlbox.value); $('#code').hidden = true; compose.hidden = false; }
    st.mode = m; $('#findbar').hidden = true; drawToolbar();
  };
  /* ---------- toolbar ----------
     Toolbar buttons, menus, dialogs and the file picker all take the browser's selection away from
     the post. The last selection inside the post is remembered and put back before each command. */
  let savedRange = null;
  const inCompose = n => n && (n === compose || compose.contains(n));
  const saveSel = () => { const s = getSelection(); if (s.rangeCount && inCompose(s.anchorNode)) savedRange = s.getRangeAt(0).cloneRange(); };
  const restoreSel = () => {
    compose.focus({ preventScroll: true });
    const s = getSelection();
    if (savedRange && inCompose(savedRange.startContainer)) { s.removeAllRanges(); s.addRange(savedRange); }
    else if (!(s.rangeCount && inCompose(s.anchorNode))) { const r = document.createRange(); r.selectNodeContents(compose); r.collapse(false); s.removeAllRanges(); s.addRange(r); }
  };
  const exec = (c, v) => { restoreSel(); document.execCommand(c, false, v); saveSel(); updateToolbar(); };
  /* Blogger-style toolbar state: active B/I/U/S, current font and paragraph style */
  const updateToolbar = () => {
    if (st.mode !== 'compose') return;
    const q = c => { try { return document.queryCommandState(c); } catch (e) { return false; } };
    [['bold', 'bold'], ['italic', 'italic'], ['underline', 'underline'], ['strike', 'strikeThrough']].forEach(([t, c]) => { const b = $(`#etb [data-t="${t}"]`); if (b) b.classList.toggle('on', q(c)); });
    let fv = ''; try { fv = (document.queryCommandValue('fontName') || '').replace(/["']/g, '').toLowerCase(); } catch (e) {}
    const f = FONTS.find(x => x[0].replace(/["']/g, '').toLowerCase().split(',')[0].trim() === fv.split(',')[0].trim());
    const fl = $('#etb [data-t="font"] .lbl'); if (fl) fl.textContent = f ? f[1] : 'Sans Serif';
    let bv = ''; try { bv = (document.queryCommandValue('formatBlock') || '').toLowerCase(); } catch (e) {}
    const bk = BLOCKS.find(x => x[0] === bv);
    const bl = $('#etb [data-t="block"] .lbl'); if (bl) bl.textContent = bk && bv !== 'div' ? bk[1] : 'Normal';
  };
  document.onselectionchange = () => { if (!document.body.contains(compose)) { document.onselectionchange = null; return; } const s = getSelection(); if (s.rangeCount && inCompose(s.anchorNode)) { saveSel(); updateToolbar(); } };
  const B = (id, icon, title) => `<button class="ib" data-t="${id}" title="${title}">${ic(icon)}</button>`;
  const drawToolbar = () => {
    $('#etb').innerHTML = st.mode === 'compose'
      ? `<button class="ib vsw" data-t="view" title="Compose view">${ic('edit')}${ic('arrow_drop_down', 'dd')}</button><span class="sep"></span>
        ${B('undo', 'undo', 'Undo')}${B('redo', 'redo', 'Redo')}<span class="sep"></span>
        <button class="sel" data-t="font" title="Font"><span class="lbl">Sans Serif</span>${ic('arrow_drop_down')}</button><button class="sel" data-t="size" title="Font size">${ic('format_size')}${ic('arrow_drop_down')}</button>
        <button class="sel" data-t="block" title="Paragraph style"><span class="lbl">Normal</span>${ic('arrow_drop_down')}</button><span class="sep"></span>
        ${B('bold', 'format_bold', 'Bold')}${B('italic', 'format_italic', 'Italic')}${B('underline', 'format_underlined', 'Underline')}${B('strike', 'strikethrough_s', 'Strikethrough')}${B('color', 'format_color_text', 'Text color')}<span class="sep"></span>
        ${B('link', 'link', 'Link')}<button class="sel" data-t="image" title="Insert image">${ic('image')}${ic('arrow_drop_down')}</button><button class="sel" data-t="video" title="Insert video">${ic('movie')}${ic('arrow_drop_down')}</button>${B('emoji', 'insert_emoticon', 'Emoji')}
        <span class="sep"></span>${B('more', 'more_vert', 'More options')}`
      : `<button class="ib vsw" data-t="view" title="HTML view">${ic('code')}${ic('arrow_drop_down', 'dd')}</button><span class="sep"></span>
        ${B('undo', 'undo', 'Undo')}${B('redo', 'redo', 'Redo')}<span class="sep"></span>${B('find', 'search', 'Search')}${B('replace', 'find_replace', 'Search and replace')}<span class="sep"></span>
        ${B('format', 'format_align_left', 'Format HTML')}<span class="sep"></span>
        ${B('hbold', 'format_bold', 'Bold')}${B('hitalic', 'format_italic', 'Italic')}${B('hstrike', 'strikethrough_s', 'Strikethrough')}${B('hquote', 'format_quote', 'Quote')}<span class="sep"></span>
        ${B('hlink', 'link', 'Link')}<button class="sel" data-t="image" title="Insert image">${ic('image')}${ic('arrow_drop_down')}</button><button class="sel" data-t="video" title="Insert video">${ic('movie')}${ic('arrow_drop_down')}</button>`;
  };
  const wrapSel = (a, b) => { htmlbox.focus(); const s = htmlbox.selectionStart, e = htmlbox.selectionEnd; document.execCommand('insertText', false, a + htmlbox.value.slice(s, e) + b); renderHL(); };
  const insertHTML = h => { if (st.mode === 'compose') exec('insertHTML', h); else { htmlbox.focus(); document.execCommand('insertText', false, h); renderHL(); } };
  const linkDialog = async () => {
    const selText = st.mode === 'compose' ? (savedRange ? savedRange.toString() : '') : htmlbox.value.slice(htmlbox.selectionStart, htmlbox.selectionEnd);
    let vals = null;
    const ok = await dialog({ title: 'Edit link', body: `${mfHTML('lkt', 'Text to display', selText)}${mfHTML('lku', 'Link', '', { type: 'url', ph: 'https://' })}
      <div class="mrow"><span class="lbl">Open this link in a new window</span>${swHTML('lkn', false)}</div><div class="mrow"><span class="lbl">Add 'rel=nofollow' attribute</span>${swHTML('lkf', false)}</div>`,
      actions: [{ label: 'Cancel', value: false }, { label: 'Apply', value: true, acc: true, check: sc => { vals = { t: $('#lkt', sc).value, u: $('#lku', sc).value.trim(), n: $('#lkn', sc).checked, f: $('#lkf', sc).checked }; return !!vals.u; } }], onOpen: wireFields });
    if (!ok || !vals) return;
    const a = `<a href="${esc(vals.u)}"${vals.n ? ' target="_blank"' : ''}${vals.f ? ' rel="nofollow"' : ''}>${esc(vals.t || vals.u)}</a>`;
    insertHTML(a);
  };
  const imageMenu = el => menu(el, [{ label: 'Upload from computer', icon: 'cloud_upload', value: 'up' }, { label: 'By URL', icon: 'link', value: 'url' }], async v => {
    if (v === 'up') return $('#imgfile').click();
    let u = null;
    const ok = await dialog({ title: 'Add image by URL', body: mfHTML('imu', 'Paste an image URL here', '', { type: 'url' }) + mfHTML('ima', 'Alt text (optional)', ''), actions: [{ label: 'Cancel', value: false }, { label: 'Select', value: true, acc: true, check: sc => { u = [$('#imu', sc).value.trim(), $('#ima', sc).value]; return !!u[0]; } }], onOpen: wireFields });
    if (ok && u) insertHTML(`<div class="separator" style="clear: both; text-align: center;"><img alt="${esc(u[1])}" border="0" src="${esc(u[0])}" style="max-width:100%;height:auto"></div>\n`);
  });
  const videoMenu = el => menu(el, [{ label: 'YouTube', icon: 'movie', value: 'yt' }], async () => {
    let id = null;
    const ok = await dialog({ title: 'Select a video', body: mfHTML('ytu', 'Paste a YouTube link', '', { type: 'url' }), actions: [{ label: 'Cancel', value: false }, { label: 'Select', value: true, acc: true, check: sc => { id = ($('#ytu', sc).value.match(/(?:v=|youtu\.be\/|embed\/|shorts\/)([\w-]{6,})/) || [])[1]; if (!id) snack('That is not a YouTube link.'); return !!id; } }], onOpen: wireFields });
    if (ok && id) insertHTML(`<div class="separator" style="clear: both; text-align: center;"><iframe allowfullscreen="" class="BLOG_video_class" height="266" src="https://www.youtube.com/embed/${id}" width="320" youtube-src-id="${id}"></iframe></div>\n`);
  });
  $('#etb').onmousedown = e => { if (e.target.closest('[data-t]')) e.preventDefault(); };
  $('#etb').onclick = e => {
    const b = e.target.closest('[data-t]'); if (!b) return; const t = b.dataset.t;
    const A = {
      view: () => menu(b, [{ label: 'Compose view', icon: 'edit', value: 'compose', on: st.mode === 'compose' }, { label: 'HTML view', icon: 'code', value: 'html', on: st.mode === 'html' }], setMode),
      undo: () => { if (st.mode === 'compose') exec('undo'); else { htmlbox.focus(); document.execCommand('undo'); renderHL(); } },
      redo: () => { if (st.mode === 'compose') exec('redo'); else { htmlbox.focus(); document.execCommand('redo'); renderHL(); } },
      font: () => { const cur = ($('.lbl', b) || {}).textContent; menu(b, FONTS.map(x => ({ label: x[1], value: x[0], style: 'font-family:' + x[0], on: x[1] === cur })), v => exec('fontName', v)); },
      size: () => menu(b, SIZES.map(x => ({ label: x[1], value: x[2] })), v => exec('fontSize', v)),
      block: () => menu(b, BLOCKS.map(x => ({ label: x[1], value: x[0] })), v => exec('formatBlock', '<' + v + '>')),
      bold: () => exec('bold'), italic: () => exec('italic'), underline: () => exec('underline'), strike: () => exec('strikeThrough'),
      color: () => { const m = menu(b, [{ head: 'Text color' }], () => {}); m.insertAdjacentHTML('beforeend', `<div style="display:grid;grid-template-columns:repeat(8,24px);gap:4px;padding:8px 16px">${COLORS.map(c => `<button data-c="${c}" title="${c}" style="width:24px;height:24px;border-radius:3px;border:1px solid #555;background:${c};cursor:pointer"></button>`).join('')}</div>`);
        m.onclick = ev => { const c = ev.target.closest('[data-c]'); if (c) { closeMenus(); exec('foreColor', c.dataset.c); } }; },
      link: linkDialog, hlink: linkDialog,
      image: () => imageMenu(b), video: () => videoMenu(b),
      emoji: () => { const m = menu(b, [{ head: 'Emoji' }], () => {}); m.insertAdjacentHTML('beforeend', `<div style="display:grid;grid-template-columns:repeat(8,32px);gap:2px;padding:4px 12px;font-size:20px">${EMOJI.map(x => `<button data-e="${x}" style="border:0;background:none;cursor:pointer;height:32px">${x}</button>`).join('')}</div>`);
        m.onclick = ev => { const c = ev.target.closest('[data-e]'); if (c) { closeMenus(); exec('insertText', c.dataset.e); } }; },
      more: () => menu(b, [{ label: 'Left', icon: 'format_align_left', value: 'justifyLeft' }, { label: 'Center', icon: 'format_align_center', value: 'justifyCenter' }, { label: 'Right', icon: 'format_align_right', value: 'justifyRight' },
        { label: 'Justify', icon: 'format_align_justify', value: 'justifyFull' }, { sep: 1 }, { label: 'Numbered list', icon: 'format_list_numbered', value: 'insertOrderedList' }, { label: 'Bulleted list', icon: 'format_list_bulleted', value: 'insertUnorderedList' },
        { label: 'Quote', icon: 'format_quote', value: 'quote' }, { label: 'Remove link', icon: 'link', value: 'unlink' }, { label: 'Remove formatting', icon: 'format_clear', value: 'removeFormat' }, { sep: 1 }, { label: 'Insert jump break', icon: 'content_cut', value: 'jump' }, { label: 'Horizontal line', icon: 'horizontal_rule', value: 'insertHorizontalRule' }],
        v => v === 'quote' ? exec('formatBlock', '<blockquote>') : v === 'jump' ? exec('insertHTML', '<div class="jump" contenteditable="false"></div><div><br></div>') : exec(v), { width: 230 }),
      find: () => openFind(false), replace: () => openFind(true),
      format: () => { htmlbox.value = formatHTML(htmlbox.value); renderHL(); htmlbox.dispatchEvent(new Event('input')); },
      hbold: () => wrapSel('<b>', '</b>'), hitalic: () => wrapSel('<i>', '</i>'), hstrike: () => wrapSel('<strike>', '</strike>'), hquote: () => wrapSel('<blockquote>', '</blockquote>')
    };
    if (A[t]) A[t]();
  };
  drawToolbar(); updateToolbar();
  /* find / replace in HTML view */
  const openFind = rep => { if ($('#findbar').hidden) slide($('#findbar'), true); $('#fr').hidden = $('#frep').hidden = $('#frall').hidden = !rep; $('#fq').focus(); };
  const findNext = () => {
    const q = $('#fq').value; if (!q) return false;
    let i = htmlbox.value.toLowerCase().indexOf(q.toLowerCase(), htmlbox.selectionEnd);
    if (i < 0) i = htmlbox.value.toLowerCase().indexOf(q.toLowerCase());
    if (i < 0) { snack('No results'); return false; }
    htmlbox.focus(); htmlbox.setSelectionRange(i, i + q.length);
    const line = htmlbox.value.slice(0, i).split('\n').length; const el = $(`.l[data-n="${line}"]`, hl); if (el) el.scrollIntoView({ block: 'center' });
    return true;
  };
  $('#fnext').onclick = findNext; $('#fq').onkeydown = e => { if (e.key === 'Enter') findNext(); };
  $('#frep').onclick = () => { const q = $('#fq').value; if (htmlbox.value.slice(htmlbox.selectionStart, htmlbox.selectionEnd).toLowerCase() === q.toLowerCase() && q) { document.execCommand('insertText', false, $('#fr').value); renderHL(); } findNext(); };
  $('#frall').onclick = () => { const q = $('#fq').value; if (!q) return; const n = htmlbox.value.split(q).length - 1; htmlbox.value = htmlbox.value.split(q).join($('#fr').value); renderHL(); snack(n + ' replaced'); };
  $('#fclose').onclick = () => slide($('#findbar'), false);
  /* image upload */
  $('#imgfile').onchange = async e => {
    const file = e.target.files[0]; if (!file) return;
    try { snack('Uploading image…', 0); const url = await uploadImage(file);
      insertHTML(`<div class="separator" style="clear: both; text-align: center;"><img alt="" border="0" src="${url}" loading="lazy" style="max-width:100%;height:auto"></div>\n`);
      snack(/^https?:/.test(url) ? 'Image added. It shows once the media site has deployed (about a minute).' : 'Image added', 6000);
    } catch (err) { snack('Upload failed: ' + err.message, 8000); }
    e.target.value = '';
  };

  /* lead image: right-click an image to make it the post's lead, as the photo (16:9 crop) or as
     DynaSage branded artwork. automation/post_art.py makes the 16:9 blog image and the 3:4 social
     image from it after saving. The marker is a style rule, so nothing is added to the post HTML. */
  const lead = { src: fm.lead_source || '', style: fm.lead_style === 'branded' ? 'branded' : 'crop' };
  const leadMark = document.createElement('style'); compose.after(leadMark);
  const markLead = () => { leadMark.textContent = lead.src ? `.compose img[src="${CSS.escape(lead.src)}"]{outline:3px solid var(--acc,#1a73e8);outline-offset:2px}` : ''; };
  markLead();
  if (kind === 'post' && !fm.automation) compose.addEventListener('contextmenu', e => {
    const img = e.target.closest('img'); if (!img) return;
    e.preventDefault();
    const src = img.getAttribute('src') || '', cur = src === lead.src;
    const at = { getBoundingClientRect: () => ({ left: e.clientX, right: e.clientX, top: e.clientY, bottom: e.clientY }) };
    menu(at, [{ head: 'Lead image' },
      { label: 'Your photo (16:9 crop)', icon: 'image', value: 'crop', on: cur && lead.style === 'crop' },
      { label: 'Branded artwork', icon: 'format_paint', value: 'branded', on: cur && lead.style === 'branded' }], v => {
      lead.src = src; lead.style = v; st.metaDirty = true; markLead();
      snack(v === 'branded' ? 'Lead image set: branded artwork. It is made a minute or two after saving.' : 'Lead image set: your photo, cropped to 16:9.', 6000);
    }, { width: 240 });
  });

  /* ---------- Post settings panel ---------- */
  const isPost = kind === 'post';
  const labelsAll = labelList(idx).map(l => l.n);
  const sec = (id, title, sub, inner) => `<div class="psec" data-s="${id}"><div class="ph">${ic(st.open[id] ? 'expand_less' : 'expand_more')}<span>${title}${sub ? `<span class="pv">${sub}</span>` : ''}</span></div>${st.open[id] ? `<div class="pb">${inner}</div>` : ''}</div>`;
  const vals = { labels: (fm.labels || []).join(', '), date: toLocalInput(fm.date), url: fm.url || '', location: fm.location || '', desc: fm.description || '', comments: fm.comments === false ? (fm.comments_hide ? 'hide' : 'noshow') : 'allow', robots: fm.release === 'noindex' ? 'noindex' : 'default', hidden: fm.release === 'hidden' };
  const drawPS = () => {
    const pubSub = st.dateMode === 'auto' ? 'Automatic' : longStamp(fromLocalInput(vals.date));
    $('#ps').innerHTML = `<h4>${isPost ? 'Post' : 'Page'} settings</h4>
      ${isPost ? sec('labels', 'Labels', st.open.labels ? '' : esc(vals.labels), `${mfHTML('plab', 'Separate labels by commas', vals.labels)}<div class="sugg" id="psugg"></div>`) : ''}
      ${sec('pub', live ? 'Published on' : 'Published', pubSub, `${radioHTML('pd', 'auto', 'Automatic', st.dateMode === 'auto')}${radioHTML('pd', 'set', 'Set date and time', st.dateMode === 'set')}
        ${st.dateMode === 'set' ? `<div class="mf"><input type="datetime-local" id="pdate" value="${vals.date}"><div class="hint">India time (Asia/Kolkata). A future date schedules the post.</div></div>` : ''}`)}
      ${sec('plink', 'Permalink', st.plink === 'auto' && !vals.url ? '' : esc(vals.url), `${radioHTML('pl', 'auto', 'Automatic Permalink', st.plink === 'auto')}${radioHTML('pl', 'custom', 'Custom Permalink', st.plink === 'custom')}
        ${st.plink === 'custom' ? mfHTML('purl', '', vals.url, { ph: isPost ? '/2026/11/my-post.html' : '/p/my-page.html' }) : `<div class="hint" style="color:var(--muted);font-size:14px;padding:4px 0 0 12px">${esc(vals.url || (isPost ? '/YYYY/MM/' : '/p/') + blogSlug($('#etitle') ? $('#etitle').value || 'title' : 'title') + '.html')}</div>`}
        ${live && !isNew ? '<div class="hint" style="color:var(--muted);font-size:13px;margin-top:8px">Changing a published address breaks links to it. Add the old one under Settings → Custom redirects.</div>' : ''}`)}
      ${settings.searchDescriptionEnabled !== false ? sec('desc', 'Search Description', '', mfHTML('pdesc', '', vals.desc, { textarea: true, rows: 3, max: 150 })) : ''}
      ${sec('robots', 'Custom Robots Tags', vals.robots === 'noindex' ? 'noindex' : 'Default', `${radioHTML('pr', 'default', 'Default', vals.robots === 'default')}${radioHTML('pr', 'noindex', 'noindex (keep it off search engines)', vals.robots === 'noindex')}`)}
      ${sec('opt', 'Options', '', `<div class="grp" style="margin-top:4px">Reader comments</div>${radioHTML('pc', 'allow', 'Allow', vals.comments === 'allow')}${radioHTML('pc', 'noshow', 'Do not allow, show existing', vals.comments === 'noshow')}${radioHTML('pc', 'hide', 'Do not allow, hide existing', vals.comments === 'hide')}
        <div class="mrow" style="margin-top:12px"><span><span class="lbl">Hide from blog</span><div class="sub">Staged release: keep it off the blog without deleting it</div></span>${swHTML('phid', vals.hidden)}</div>
        ${fm.automation ? '<div class="hint" style="color:var(--muted);font-size:13px">Created by automation.</div>' : ''}`)}`;
    wireFields($('#ps'));
    $$('.psec .ph', $('#ps')).forEach(h => h.onclick = () => { const id = h.parentNode.dataset.s; collect(); st.open[id] = !st.open[id]; drawPS(); });
    if ($('#plab')) { const inp = $('#plab'); const draw = () => { const parts = inp.value.split(','), cur = parts[parts.length - 1].trim().toLowerCase(); const have = new Set(parts.map(s => s.trim().toLowerCase()));
        const m = cur ? labelsAll.filter(l => l.toLowerCase().includes(cur) && !have.has(l.toLowerCase())).slice(0, 8) : []; $('#psugg').innerHTML = m.map(l => `<div data-l="${esc(l)}">${esc(l)}</div>`).join('') || '<div class="none">No matching suggestions</div>'; };
      inp.oninput = () => { st.metaDirty = true; draw(); }; draw();
      $('#psugg').onclick = e => { const d = e.target.closest('[data-l]'); if (!d) return; const parts = inp.value.split(','); parts[parts.length - 1] = ' ' + d.dataset.l; inp.value = parts.join(',').replace(/^\s+/, '') + ', '; inp.focus(); draw(); }; }
    $$('input[name=pd]', $('#ps')).forEach(r => r.onchange = () => { collect(); st.dateMode = r.value; st.metaDirty = true; if (r.value === 'set' && !vals.date) vals.date = toLocalInput(); drawPS(); updPub(); });
    $$('input[name=pl]', $('#ps')).forEach(r => r.onchange = () => { collect(); st.plink = r.value; st.metaDirty = true; drawPS(); });
    $$('#ps input, #ps textarea').forEach(i => i.addEventListener('change', () => { st.metaDirty = true; collect(); updPub(); }));
  };
  const collect = () => {
    if ($('#plab')) vals.labels = $('#plab').value;
    if ($('#pdate')) vals.date = $('#pdate').value;
    if ($('#purl')) vals.url = $('#purl').value.trim();
    if ($('#pdesc')) vals.desc = $('#pdesc').value;
    const pc = $('input[name=pc]:checked'); if (pc) vals.comments = pc.value;
    const pr = $('input[name=pr]:checked'); if (pr) vals.robots = pr.value;
    if ($('#phid')) vals.hidden = $('#phid').checked;
  };
  const willSchedule = () => st.dateMode === 'set' && fromLocalInput(vals.date) > new Date();
  const updPub = () => { $('#pubLbl').textContent = live && !willSchedule() ? 'Update' : willSchedule() ? 'Schedule' : (live ? 'Update' : 'Publish'); };
  drawPS(); updPub();

  /* ---------- save ---------- */
  const save = async publish => {
    collect();
    const title = $('#etitle').value.trim();
    if (publish && !title) { snack('Add a title first'); $('#etitle').focus(); return false; }
    const bodyHTML = body();
    const date = st.dateMode === 'auto' ? (live && fm.date ? new Date(fm.date) : new Date()) : fromLocalInput(vals.date);
    let url = st.plink === 'custom' ? vals.url : (fm.url && !isNew ? fm.url : '');
    if (!url) {
      const slug = blogSlug(title || 'untitled');
      if (kind === 'page') url = '/p/' + slug + '.html';
      else { const ist = istISO(date); url = `/${ist.slice(0, 4)}/${ist.slice(5, 7)}/${slug}.html`; }
    }
    if (kind === 'post' && !/^\/\d{4}\/\d{2}\/[^\/]+\.html$/.test(url)) { snack('A post address must look like /YYYY/MM/name.html'); return false; }
    if (kind === 'page' && !/^\/p\/[^\/]+\.html$/.test(url)) { snack('A page address must look like /p/name.html'); return false; }
    const path = kind === 'page' ? 'content/p' + url.slice(2) : 'content/posts' + url;
    if ((isNew || path !== f) && await getFile(path)) { snack('Another ' + kind + ' already uses ' + url); return false; }
    const nf = Object.assign({}, fm, derived(bodyHTML), { title, url, date: istISO(date), lastmod: istISO(new Date()), description: vals.desc.trim() });
    nf.comments = vals.comments === 'allow'; if (vals.comments === 'hide') nf.comments_hide = true; else delete nf.comments_hide;
    if (isPost) nf.labels = sortLabels(vals.labels.split(',')); else { nf.type = 'page'; delete nf.labels; delete nf.snippet; }
    if (vals.location) nf.location = vals.location; else delete nf.location;
    setRelease(nf, vals.hidden ? 'hidden' : vals.robots === 'noindex' ? 'noindex' : 'published');
    if (!publish) nf.draft = true;
    if (isPost && !fm.automation) {
      // lead photo: the right-clicked one while it is still in the post, else the first image
      const imgs = [...bodyHTML.matchAll(/<img\b[^>]*?\ssrc\s*=\s*["']([^"']+)["']/gi)].map(m => m[1].replace(/&amp;/g, '&'));
      const src = lead.src && imgs.includes(lead.src) ? lead.src : nf.image;
      if (src && !/^data:/i.test(src)) { nf.lead_source = src; nf.lead_style = lead.style; } else { delete nf.lead_source; delete nf.lead_style; }
      if (fm.art_source && fm.art_source === nf.lead_source && fm.art_style === nf.lead_style && fm.image) {
        nf.image = fm.image; if (fm.social_image) nf.social_image = fm.social_image;   // artwork still current
      } else {
        // new photo or style: show the photo until post_art.py replaces it with the new artwork
        if (nf.lead_source) nf.image = nf.lead_source;
        delete nf.social_image; delete nf.art_source; delete nf.art_style;
      }
    }
    const order = (doc.order || ['title', 'date', 'lastmod', 'url', 'type', 'labels', 'author', 'image', 'snippet', 'summary_text', 'description', 'blogger_id', 'comments', 'comment_count', 'release', 'build', 'draft']).slice();
    const media = ['social_image', 'lead_source', 'lead_style', 'art_source', 'art_style'].filter(k => !order.includes(k));
    if (media.length) order.splice(order.includes('image') ? order.indexOf('image') + 1 : order.length, 0, ...media);
    const changes = [{ path, text: dumpDoc(nf, bodyHTML, order) }];
    if (!isNew && path !== f) changes.push({ path: f, delete: true });
    snack(publish ? (willSchedule() ? 'Scheduling…' : 'Publishing…') : 'Saving…', 0);
    try {
      await commit(changes, `${isNew ? 'Create' : publish ? 'Publish' : 'Save'} ${kind} "${title || '(Untitled)'}" (${url})`);
      if (!isNew && path !== f) setPending(f, null);
      setPending(path, { f: path, t: title, u: url, d: nf.date, l: nf.labels || [], s: nf.draft ? 'draft' : nf.release === 'hidden' ? 'hidden' : date > new Date() ? 'scheduled' : 'published', r: nf.release, k: kind, a: !!nf.automation, i: nf.image, c: nf.comment_count || 0 });
      index = null; allLabels = null;
      return true;
    } catch (err) { snack('Could not save: ' + err.message, 8000); return false; }
  };
  const leave = async () => {
    if (dirty()) {
      if (!live) { if (!(await save(false))) return; snack('Draft saved'); }
      else if (!(await confirmBox('Your unsaved changes will be lost.', 'Leave', 'Leave without updating?'))) { leaveGuard = guard; return; }
    }
    location.hash = view.name;
  };
  const guard = async () => { if (!dirty()) return true; if (!live) { const ok = await save(false); if (ok) snack('Draft saved'); return ok; } return confirmBox('Your unsaved changes will be lost.', 'Leave', 'Leave without updating?'); };
  leaveGuard = guard;
  window.onbeforeunload = e => { if (leaveGuard && dirty()) { e.preventDefault(); e.returnValue = ''; } };
  $('#pubBtn').onclick = async () => {
    collect();
    const verb = $('#pubLbl').textContent;
    if (verb !== 'Update' && !await confirmBox(verb === 'Schedule' ? `Schedule this ${kind}? It goes live on ${longStamp(fromLocalInput(vals.date))} (with the next hourly build).` : `Publish this ${kind}?`, 'Confirm')) return;
    $('#pubBtn').disabled = true;
    const ok = await save(true);
    $('#pubBtn').disabled = false;
    if (ok) { leaveGuard = null; snack(verb === 'Update' ? `${kind === 'page' ? 'Page' : 'Post'} updated` : verb === 'Schedule' ? 'Scheduled' : `${kind === 'page' ? 'Page' : 'Post'} published. It's live in about 2–4 minutes.`, 6000); location.hash = view.name; }
  };
  $('#prevBtn').onclick = () => openPreview($('#etitle').value, body());
  $('#prevDd').onclick = e => menu(e.currentTarget, [{ label: 'Preview', icon: 'remove_red_eye', value: 'p' }]
      .concat(live && fm.url ? [{ label: 'View on blog', icon: 'open_in_new', value: 'v' }] : [])
      .concat([{ sep: 1 }, live ? { label: 'Revert to draft', icon: 'cancel_schedule_send', value: 'draft' } : { label: 'Save draft', icon: 'save', value: 'save' }])
      .concat(isNew ? [] : [{ label: 'Move to trash', icon: 'delete', value: 'trash' }]),
    async v => {
      if (v === 'p') return openPreview($('#etitle').value, body());
      if (v === 'v') return window.open(SITE + fm.url, '_blank');
      if (v === 'save') { const ok = await save(false); if (ok) { leaveGuard = null; snack('Draft saved'); location.hash = view.name; } return; }
      if (v === 'draft') { if (!await confirmBox(`Revert this ${kind} to draft? It will no longer appear on your blog.`, 'Revert')) return; const ok = await save(false); if (ok) { leaveGuard = null; snack('Reverted to draft'); location.hash = view.name; } return; }
      if (v === 'trash') { if (!await confirmBox(`Move this ${kind} to trash?`, 'Move to trash')) return; leaveGuard = null; await postAction('trash-now', [f], kind); location.hash = view.name; }
    }, { alignRight: true, width: 230 });
  $('#etitle').oninput = () => { if (st.plink === 'auto' && !fm.url && st.open.plink) drawPS(); };
  if (isNew) $('#etitle').focus();
}

/* HTML tokenizer for the HTML view (tags, attribute names, values, comments, entities) */
function hlTokens(src) {
  const re = /<!--[\s\S]*?(?:-->|$)|<\/?[a-zA-Z][\w:-]*(?:\s+[^\s=>\/]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?)*\s*\/?>|&[#\w]+;/g;
  const out = []; let last = 0, m;
  while ((m = re.exec(src))) {
    if (m.index > last) out.push(['', src.slice(last, m.index)]);
    const t = m[0];
    if (t.startsWith('<!--')) out.push(['cm', t]);
    else if (t[0] === '&') out.push(['en', t]);
    else {
      const tm = t.match(/^(<\/?)([a-zA-Z][\w:-]*)([\s\S]*?)(\/?>)$/);
      out.push(['tg', tm[1] + tm[2]]);
      const ar = /(\s+)([^\s=>\/]+)(?:(\s*=\s*)("[^"]*"|'[^']*'|[^\s>]+))?/g; let a, al = 0; const rest = tm[3];
      while ((a = ar.exec(rest))) { if (a.index > al) out.push(['', rest.slice(al, a.index)]); out.push(['', a[1]], ['at', a[2]]); if (a[3]) out.push(['', a[3]], ['av', a[4]]); al = ar.lastIndex; }
      if (al < rest.length) out.push(['', rest.slice(al)]);
      out.push(['tg', tm[4]]);
    }
    last = re.lastIndex;
  }
  if (last < src.length) out.push(['', src.slice(last)]);
  return out;
}
/* "Format HTML": put block-level elements on their own lines */
function formatHTML(h) {
  return h.replace(/\s*(<\/?(?:div|p|h[1-6]|ul|ol|li|table|tr|td|th|blockquote|pre|section|article|figure|figcaption|iframe)\b[^>]*>)\s*/gi, '\n$1\n').replace(/\n{2,}/g, '\n').trim() + '\n';
}

/* image upload: resize to max 1200px, WebP; stored in the media repo (second GitHub Pages site) or the blog repo */
async function uploadImage(file) {
  const img = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = URL.createObjectURL(file); });
  const scale = Math.min(1, 1200 / img.naturalWidth);
  const c = document.createElement('canvas'); c.width = Math.round(img.naturalWidth * scale); c.height = Math.round(img.naturalHeight * scale);
  c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
  const blob = await new Promise(res => c.toBlob(res, 'image/webp', 0.85));
  const b64 = await new Promise(res => { const r = new FileReader(); r.onload = () => res(r.result.split(',')[1]); r.readAsDataURL(blob); });
  const d = new Date(), name = (file.name.replace(/\.[^.]+$/, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 40) || 'image') + '-' + d.getTime().toString(36) + '.webp';
  const rel = `uploads/${d.getFullYear()}/${String(d.getMonth() + 1).padStart(2, '0')}/${name}`;
  if (cfg.media && /^[^/\s]+\/[^/\s]+$/.test(cfg.media)) {
    try {
      await gh(`/repos/${cfg.media}/contents/${rel}`, { method: 'PUT', body: JSON.stringify({ message: 'initial commit\n\nUpload image ' + name, content: b64 }) });
      return (await mediaBase()) + rel;
    } catch (e) { snack('Media repo upload failed (' + e.message + '); storing the image in the blog repo instead.', 6000); }
  }
  const path = 'static/images/' + rel;
  await commit([{ path, base64: b64 }], 'Upload image ' + name);
  return path.replace(/^static/, '');
}
let mediaBaseCache = null;
async function mediaBase() {
  if (mediaBaseCache) return mediaBaseCache;
  const h = await getFile('hugo.toml').catch(() => null);
  const m = h && h.text.match(/^\s*mediaBase\s*=\s*"([^"]+)"/m);
  const [o, r] = cfg.media.split('/');
  mediaBaseCache = (m ? m[1] : `https://${o.toLowerCase()}.github.io/${r}/`).replace(/\/?$/, '/');
  return mediaBaseCache;
}
