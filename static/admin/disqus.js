/* Comments: Disqus moderation through its API (https://disqus.com/api/docs/), plus the comments imported
   from Blogger. The public API key and the owner's access token are typed in by the owner, kept like the
   GitHub token (this device, and locked in login.json with the email and password). Never in the repository
   in the clear; the API secret is not used at all. */
'use strict';
const DQ_KEY = 'dsadmin.disqus', DQ_API = 'https://disqus.com/api/3.0/';
let dqForum = '';
function dqCreds() { try { return JSON.parse(sessionStorage.getItem(DQ_KEY) || localStorage.getItem(DQ_KEY) || 'null'); } catch (e) { return null; } }
function dqStore(c) { // same place as the GitHub token: this tab only, or this device
  sessionStorage.removeItem(DQ_KEY); localStorage.removeItem(DQ_KEY);
  if (c) (localStorage.getItem(TOKEN_KEY) ? localStorage : sessionStorage).setItem(DQ_KEY, JSON.stringify(c));
}
async function dqApi(path, params = {}, post = false, creds = dqCreds()) {
  const q = new URLSearchParams({ api_key: creds.key, access_token: creds.token });
  Object.entries(params).forEach(([k, v]) => [].concat(v).forEach(x => { if (x != null && x !== '') q.append(k, x); }));
  let r, j;
  try { r = post ? await fetch(DQ_API + path + '.json', { method: 'POST', body: q }) : await fetch(DQ_API + path + '.json?' + q, { cache: 'no-store' }); }
  catch (e) { throw new Error('Disqus could not be reached from this page. Check that ' + location.hostname + ' is in the Domains list of your Disqus application.'); }
  try { j = await r.json(); } catch (e) { throw new Error('Disqus answered with an error (' + r.status + ').'); }
  if (j.code === 0) return j;
  const why = { 5: 'Disqus does not accept the API key.', 11: 'Add ' + location.hostname + ' to the Domains list of your Disqus application.', 12: 'The access token may not do this. Give the application Read, Write and Manage Forums access.', 13: 'Too many requests this hour. Try again later.', 14: 'Too many requests this hour. Try again later.', 18: 'The access token has expired.', 22: 'This account is not a moderator of the forum.' }[j.code];
  throw new Error(why || (typeof j.response === 'string' ? j.response : 'Disqus error ' + j.code));
}
async function dqForumName() { if (!dqForum) { const h = await getFile('hugo.toml'); dqForum = tomlGet(h.text, 'disqusShortname', 'params') || ''; } return dqForum; }

/* ---------- connect ---------- */
async function dqConnect() {
  const old = dqCreds() || {}, box = await fetchLoginBox();
  let v = null;
  const res = await dialog({ title: 'Connect Disqus', body: `<p class="dtxt">From <a href="https://disqus.com/api/applications/" target="_blank">your Disqus application</a> (its Domains list must have <b>${esc(location.hostname)}</b>). The API secret is not needed.</p>
      ${mfHTML('dqk', 'API key (public)', old.key || '')}${mfHTML('dqt', 'Access token', '', { type: 'password' })}
      ${box ? `<p class="dtxt">To use it on all your devices, lock it with your admin email and password. Leave these empty to keep it on this device only.</p>${mfHTML('dqe', 'Admin email', '', { type: 'email' })}${mfHTML('dqp', 'Admin password', '', { type: 'password' })}` : ''}`,
    actions: [].concat(old.key ? [{ label: 'Disconnect', value: 'off', left: true }] : [], [{ label: 'Cancel', value: null }, { label: 'Connect', value: 'ok', acc: true, check: sc => {
      const g = id => ($('#' + id, sc) || { value: '' }).value.trim();
      v = { key: g('dqk'), token: g('dqt') || old.token || '', email: g('dqe'), pw: ($('#dqp', sc) || { value: '' }).value };
      if (!v.key || !v.token) { snack('Enter the API key and the access token'); return false; }
      if (!!v.email !== !!v.pw) { snack('Enter both the email and the password, or neither'); return false; }
      return true; } }]), onOpen: sc => { $('#dqt', sc).autocomplete = 'off'; if ($('#dqp', sc)) $('#dqp', sc).autocomplete = 'current-password'; } });
  if (res === 'off') {
    if (!await confirmBox('Disconnect Disqus on this device? If it is locked with your email and password, it comes back the next time you sign in with them; set up the sign-in again under Settings to remove it there too.', 'Disconnect')) return;
    dqStore(null); snack('Disconnected'); return commentsView();
  }
  if (res !== 'ok') return;
  const c = { key: v.key, token: v.token };
  try {
    snack('Checking…', 0);
    const me2 = (await dqApi('users/details', {}, false, c)).response, forum = await dqForumName();
    await dqApi('forums/listPosts', { forum, include: 'unapproved', limit: 1 }, false, c);
    if (v.email) {
      const p = await openLogin(v.email, v.pw, box); // throws on a wrong password
      await commit([{ path: LOGIN_FILE, text: await sealLogin(v.email, v.pw, Object.assign(p, { disqus: c })) }], 'Admin sign-in: add the Disqus connection (encrypted)');
    }
    dqStore(c); snack('Connected to Disqus as ' + (me2.name || me2.username)); commentsView();
  } catch (e) { closeSnack(); snack(e.message, 10000, { label: 'Try again', fn: dqConnect }, 'error'); }
}

/* ---------- the page ---------- */
const DQ_TABS = [['approved', 'Published'], ['unapproved', 'Awaiting'], ['spam', 'Spam'], ['deleted', 'Deleted'], ['flagged', 'Flagged'], ['blocked', 'Blocked'], ['settings', 'Settings'], ['blogger', 'From Blogger']];
const DQ_ACTS = { // [id, icon, title, api, confirmation]
  approve: ['done', 'Approve', 'posts/approve'], remove: ['delete', 'Delete', 'posts/remove', 'Delete'], restore: ['undo', 'Restore', 'posts/restore'], spam: ['report', 'Mark as spam', 'posts/spam', 'Mark as spam'] };
const DQ_FOR = { approved: ['spam', 'remove'], flagged: ['approve', 'spam', 'remove'], unapproved: ['approve', 'spam', 'remove'], spam: ['approve', 'remove'], deleted: ['restore'] };
const https = u => /^https:\/\//i.test(u || '') ? u : '';
async function commentsView() {
  const tab = view.ctab && DQ_TABS.some(t => t[0] === view.ctab) ? view.ctab : 'approved', c = dqCreds();
  loading();
  const head = `<div class="pghead"><h1>Comments</h1>${c ? `<button class="ib" id="dqSet" title="Disqus connection">${ic('settings')}</button>` : ''}</div>
    <div class="tabs dqtabs">${DQ_TABS.map(t => `<button data-ct="${t[0]}" class="${tab === t[0] ? 'on' : ''}">${t[1]}</button>`).join('')}</div>`;
  const draw = html => {
    shell(`<div class="pg">${head}<div id="dqBody">${html}</div></div>`);
    $$('[data-ct]').forEach(b => b.onclick = () => { view.ctab = b.dataset.ct; commentsView(); });
    if ($('#dqSet')) $('#dqSet').onclick = dqConnect;
  };
  if (tab === 'blogger') return bloggerComments(draw);
  if (!c) {
    draw(`<div class="empty">Connect Disqus to read, approve, answer and remove comments here.<br><br><button class="fbtn" id="dqGo" style="padding-left:24px">Connect Disqus</button><br><br>
      <a href="https://${esc(await dqForumName().catch(() => ''))}.disqus.com/admin/moderate/" target="_blank">Or moderate them on disqus.com</a></div>`);
    $('#dqGo').onclick = dqConnect; return;
  }
  try { return tab === 'blocked' ? await dqBlocked(draw) : tab === 'settings' ? await dqSettings(draw) : await dqList(tab, draw); }
  catch (e) { draw(`<div class="empty">${esc(e.message)}<br><br><button class="mbtn" id="dqRe">Try again</button> <button class="mbtn" id="dqFix">Disqus connection</button></div>`); $('#dqRe').onclick = commentsView; $('#dqFix').onclick = dqConnect; }
}
async function dqList(tab, draw) {
  const forum = await dqForumName(), sel = new Set(); let posts = [], cursor = null;
  const load = async () => { const j = await dqApi('forums/listPosts', { forum, include: tab, limit: 50, related: 'thread', order: 'desc', cursor: cursor && cursor.next }); posts = posts.concat(j.response); cursor = j.cursor && j.cursor.hasNext ? j.cursor : null; };
  await load();
  const text = p => p.raw_message || plainText(p.message || '');
  const row = p => { const a = p.author || {}, t = typeof p.thread === 'object' ? p.thread : null, av = https(a.avatar && ((a.avatar.small && a.avatar.small.cache) || a.avatar.cache));
    return `<div class="crow cmt${sel.has(p.id) ? ' on' : ''}" data-p="${esc(p.id)}"><label class="radio pick"><input type="checkbox"${sel.has(p.id) ? ' checked' : ''} aria-label="Select"></label>
      <span class="avatar" style="width:40px;height:40px">${esc((a.name || '?')[0].toUpperCase())}${av ? `<img src="${esc(av)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>
      <div class="cb2"><div class="who">${esc(a.name || 'Anonymous')}${p.isFlagged ? ' <span class="auto">Flagged</span>' : ''}</div>
      <div class="meta">${t ? `on <a href="${esc(https(t.link) || '#')}" target="_blank">${esc(t.clean_title || t.title || 'a post')}</a> · ` : ''}${esc(new Date(p.createdAt + (/Z$/.test(p.createdAt) ? '' : 'Z')).toLocaleString())}${p.likes ? ` · ${p.likes} like${p.likes > 1 ? 's' : ''}` : ''}${t && t.isClosed ? ' · comments closed' : ''}</div>
      <div class="txt">${esc(text(p)).replace(/\n+/g, '<br>')}</div><div class="creply"></div></div>
      <div class="cacts">${(DQ_FOR[tab] || []).map(k => `<button class="ib" data-do="${k}" title="${DQ_ACTS[k][1]}">${ic(DQ_ACTS[k][0])}</button>`).join('')}${tab === 'approved' || tab === 'unapproved' || tab === 'flagged' ? `<button class="ib" data-do="reply" title="Reply">${ic('reply')}</button>` : ''}<button class="ib" data-do="more" title="More">${ic('more_vert')}</button></div></div>`; };
  /* the selection bar is the one of the Posts page */
  const bar = () => { const b = $('#dqBar'); if (!b) return; b.hidden = !sel.size; $('#dqN').textContent = `${sel.size} of ${posts.length}`; $('#dqAll').innerHTML = ic(sel.size === posts.length ? 'check_box' : 'indeterminate_check_box', 'cb on');
    $$('.cmt').forEach(r => { const on = sel.has(r.dataset.p); r.classList.toggle('on', on); $('.pick input', r).checked = on; }); };
  const render = () => {
    draw(`<div class="selbar dqbar" id="dqBar" hidden><button class="ib" id="dqAll" title="Select all"></button><span class="n" id="dqN"></span>${(DQ_FOR[tab] || []).map(k => `<button class="ib" data-bulk="${k}" title="${DQ_ACTS[k][1]}">${ic(DQ_ACTS[k][0])}</button>`).join('')}<span style="flex:1"></span><button class="mbtn" id="dqNone">Cancel</button></div>
      ${posts.map(row).join('') || '<div class="empty">No comments</div>'}${cursor ? '<div class="more"><button class="mbtn" id="dqMore">Load more</button></div>' : ''}`);
    bar();
    if ($('#dqMore')) $('#dqMore').onclick = async e => { e.target.disabled = true; try { await load(); render(); } catch (x) { snack(x.message, 8000, null, 'error'); e.target.disabled = false; } };
    $('#dqNone').onclick = () => { sel.clear(); bar(); };
    $('#dqAll').onclick = () => { if (sel.size === posts.length) sel.clear(); else posts.forEach(p => sel.add(p.id)); bar(); };
    $$('[data-bulk]').forEach(b => b.onclick = () => act(b.dataset.bulk, [...sel]));
    const body = $('#dqBody');
    body.onchange = e => { const r = e.target.closest('.cmt'); if (r && e.target.type === 'checkbox') { e.target.checked ? sel.add(r.dataset.p) : sel.delete(r.dataset.p); bar(); } };
    body.onclick = e => { const b = e.target.closest('[data-do]'); if (!b) return; const p = posts.find(x => x.id === b.closest('.cmt').dataset.p);
      if (b.dataset.do === 'reply') return reply(b.closest('.cmt'), p);
      if (b.dataset.do === 'more') return more(b, p);
      act(b.dataset.do, [p.id]); };
  };
  const act = async (k, ids) => {
    const [, title, api, ask] = DQ_ACTS[k];
    if (ids.length > 1 && ask && !await confirmBox(`${title}: ${ids.length} comments?`, ask)) return;
    try {
      snack('Saving…', 0); await dqApi(api, { post: ids }, true);
      posts = posts.filter(p => !ids.includes(p.id)); ids.forEach(i => sel.delete(i)); render();
      const done = { approve: 'approved', remove: 'deleted', restore: 'restored', spam: 'marked as spam' }[k], undo = { approve: null, remove: 'posts/restore', spam: 'posts/approve' }[k];
      snack((ids.length > 1 ? ids.length + ' comments ' : 'Comment ') + done, 6000, undo ? { label: 'Undo', fn: async () => { try { await dqApi(undo, { post: ids }, true); commentsView(); } catch (e) { snack(e.message, 8000, null, 'error'); } } } : null, 'done');
    } catch (e) { snack(e.message, 8000, null, 'error'); }
  };
  const reply = (el, p) => {
    const box = $('.creply', el); if (box.innerHTML) { box.innerHTML = ''; return; }
    box.innerHTML = mfHTML('dqr' + p.id, 'Reply to ' + ((p.author || {}).name || 'this comment'), '', { textarea: true, rows: 3 }) + '<div class="cra"><button class="tbtn">Cancel</button><button class="tbtn acc">Reply</button></div>';
    const ta = $('textarea', box), [no, go] = $$('button', box); ta.focus();
    no.onclick = () => { box.innerHTML = ''; };
    go.onclick = async () => { const m = ta.value.trim(); if (!m) return snack('Enter a reply'); go.disabled = true;
      try { await dqApi('posts/create', { message: m, parent: p.id }, true); box.innerHTML = ''; snack('Reply posted', 4000, null, 'done'); if (tab === 'approved') commentsView(); }
      catch (e) { go.disabled = false; snack(e.message, 8000, null, 'error'); } };
  };
  const more = (b, p) => {
    const t = typeof p.thread === 'object' ? p.thread : null, a = p.author || {};
    const run = async (api, params, msg) => { try { await dqApi(api, params, true); snack(msg, 4000, null, 'done'); } catch (e) { snack(e.message, 8000, null, 'error'); } };
    menu(b, [].concat(https(p.url || (t && t.link)) ? [{ label: 'View on blog', icon: 'open_in_new', value: 'view' }] : [], t ? [{ label: t.isClosed ? 'Open comments on this post' : 'Close comments on this post', icon: t.isClosed ? 'lock_open' : 'lock', value: 'thread' }] : [], a.id || p.ipAddress ? [{ label: a.id ? 'Block this person' : 'Block this IP address', icon: 'block', value: 'block' }] : []), async v => {
      if (v === 'view') window.open(https(p.url || t.link), '_blank');
      if (v === 'thread') { await run(t.isClosed ? 'threads/open' : 'threads/close', { thread: t.id, forum }, t.isClosed ? 'Comments opened on this post' : 'Comments closed on this post'); commentsView(); }
      if (v === 'block' && await confirmBox(`Block ${a.name || 'this person'}? They can no longer comment on your blog.`, 'Block')) run('blacklists/add', a.id ? { forum, user: a.id } : { forum, ip: p.ipAddress }, a.id ? 'Person blocked' : 'IP address blocked');
    }, { alignRight: true, width: 260 });
  };
  render();
}
async function dqBlocked(draw) {
  const forum = await dqForumName(), list = (await dqApi('blacklists/list', { forum, limit: 100 })).response || [];
  const name = x => x.type === 'user' || (x.value && x.value.username) ? ((x.value || {}).name || (x.value || {}).username || 'User') : String(x.value);
  draw(`${list.map((x, i) => `<div class="crow" style="align-items:center"><div class="cb2"><div class="who">${esc(name(x))}</div><div class="meta">${esc(x.type || '')}${x.notes ? ' · ' + esc(x.notes) : ''}</div></div><button class="ib" data-un="${i}" title="Unblock">${ic('close')}</button></div>`).join('') || '<div class="empty">Nobody is blocked</div>'}${addBtn('dqAdd', 'Block')}`);
  $('#dqAdd').onclick = async () => {
    let v = null;
    const ok = await dialog({ title: 'Block', body: `${['email', 'ip', 'word'].map((k, i) => radioHTML('dqbt', k, { email: 'Email address', ip: 'IP address', word: 'Word (comments with it wait for approval)' }[k], !i)).join('')}${mfHTML('dqbv', 'Email, IP address or word', '')}`,
      actions: [{ label: 'Cancel', value: false }, { label: 'Block', value: true, acc: true, check: sc => { v = { k: $('input[name=dqbt]:checked', sc).value, x: $('#dqbv', sc).value.trim() }; if (!v.x) { snack('Enter something to block'); return false; } return true; } }] });
    if (!ok) return;
    try { await dqApi('blacklists/add', { forum, [v.k]: v.x }, true); snack('Blocked', 4000, null, 'done'); commentsView(); } catch (e) { snack(e.message, 8000, null, 'error'); }
  };
  $$('[data-un]').forEach(b => b.onclick = async () => { const x = list[+b.dataset.un], t = x.type === 'user' ? 'user' : x.type;
    if (!await confirmBox(`Unblock ${name(x)}?`, 'Unblock')) return;
    try { await dqApi('blacklists/remove', { forum, [t]: t === 'user' ? (x.value || {}).id : x.value }, true); snack('Unblocked', 4000, null, 'done'); commentsView(); } catch (e) { snack(e.message, 8000, null, 'error'); } });
}
/* forum settings the API can change; each is read back after saving, as Disqus may ignore what a plan does not allow */
const DQ_SETS = [
  ['Who can comment', [['allowAnonPost', 'Allow guests', 'People can comment without an account']]],
  ['Moderation', [['validateAllPosts', 'Approve every comment first', 'New comments wait under Awaiting'], ['unapproveLinks', 'Hold comments with links', 'They wait under Awaiting'], ['unapproveNewUsersEnabled', 'Hold comments from new people', 'Until they have been around for the days below'], ['daysUnapproveNewUsers', 'Days for new people', 'number', 1, 99], ['flaggingEnabled', 'Let readers flag comments', ''], ['flagThreshold', 'Hold a comment after this many flags', 'number', 0, 100], ['daysThreadAlive', 'Close comments after (days, 0 = never)', 'number', 0, 10000]]],
  ['Display', [['sort', 'Order', 'select', [[4, 'Best'], [2, 'Newest'], [1, 'Oldest']]], ['colorScheme', 'Colors', 'select', [['auto', 'Automatic'], ['dark', 'Dark'], ['light', 'Light']]], ['votingType', 'Voting', 'select', [[0, 'Up and down'], [1, 'Down votes without a number'], [2, 'Up votes only'], [3, 'Off']]], ['mediaembedEnabled', 'Show images and videos in comments', ''], ['gifPickerEnabled', 'GIF button', ''], ['disableSocialShare', 'Hide the share buttons', '']]],
  ['Privacy and ads', [['disableThirdPartyTrackers', 'Turn off third-party trackers', ''], ['linkAffiliationEnabled', 'Affiliate links', 'Disqus may turn links in comments into affiliate links'], ['adsPositionTopEnabled', 'Ads above comments', ''], ['adsPositionInthreadEnabled', 'Ads between comments', ''], ['adsPositionBottomEnabled', 'Ads below comments', ''], ['adsPositionRecommendationsEnabled', 'Ads in recommendations', '']]]];
async function dqSettings(draw) {
  const forum = await dqForumName(); let F;
  const read = async () => { F = (await dqApi('forums/details', { forum })).response; };
  const val = k => { const s = F.settings || {}, rk = k === 'disableThirdPartyTrackers' ? 'disable3rdPartyTrackers' : k; return rk in s ? s[rk] : F[rk]; };
  await read();
  const name = {}; DQ_SETS.forEach(g => g[1].forEach(x => { name[x[0]] = x; }));
  const show = x => { const v = val(x[0]); return x[2] === 'select' ? ((x[3].find(o => String(o[0]) === String(v)) || [0, v == null ? 'Default' : v])[1]) : v == null ? 'Not set' : String(v); };
  draw(`<div class="set in">${DQ_SETS.map(g => `<section class="scard"><h3>${g[0]}</h3>${g[1].map(x => { const pick = x[2] === 'number' || x[2] === 'select';
    return `<div class="sr" data-k="${x[0]}"><div class="txt"><div class="k">${x[1]}</div>${pick ? `<div class="v">${esc(String(show(x)))}</div>` : x[2] ? `<div class="v">${x[2]}</div>` : ''}</div>${pick ? '' : swHTML('dq-' + x[0], !!val(x[0]))}</div>`; }).join('')}</section>`).join('')}</div>
    <p style="color:var(--muted);font-size:13px">Billing, appearance and the rest are on <a href="https://${esc(forum)}.disqus.com/admin/settings/general/" target="_blank">disqus.com</a>.</p>`);
  const save = async (k, v) => {
    try {
      snack('Saving…', 0); await dqApi('forums/update', { forum, [k]: v }, true); await read();
      const now = val(k), got = typeof now === 'boolean' ? String(+now) : String(now);
      if (got === String(v)) snack('Saved'); else snack('Disqus kept the old value. Your plan may not allow this one; try it on disqus.com.', 8000, null, 'warn');
    } catch (e) { snack(e.message, 8000, null, 'error'); }
    dqSettings(draw).catch(() => {});
  };
  $$('#dqBody .sr').forEach(r => { const x = name[r.dataset.k], sw = $('.sw input', r);
    if (sw) { sw.onchange = () => save(x[0], sw.checked ? '1' : '0'); r.onclick = e => { if (!e.target.closest('.sw')) { sw.checked = !sw.checked; sw.onchange(); } }; return; }
    r.onclick = async () => { const cur = val(x[0]);
      const v = x[2] === 'select' ? await choiceDialog(x[1], x[3].map(o => [String(o[0]), o[1]]), String(cur)) : await textDialog(x[1], cur == null ? '' : String(cur), { type: 'number', validate: s => !/^\d+$/.test(s.trim()) || +s < x[3] || +s > x[4] ? `Enter a number from ${x[3]} to ${x[4]}` : '' });
      if (v != null) save(x[0], String(v).trim()); }; });
}
/* comments imported from Blogger (data/comments.json) */
async function bloggerComments(draw) {
  const [f, idx] = await Promise.all([getFile('data/comments.json'), loadIndex()]);
  const data = f ? JSON.parse(f.text) : {}, byKey = {};
  idx.forEach(x => { byKey[x.f.replace(/^content\//, '').replace(/\.html$/, '')] = x; byKey[x.u] = x; if (x.b) byKey[x.b] = x; });
  const items = Object.entries(data).flatMap(([post, list]) => list.map(c => Object.assign({ post }, c))).sort((a, b) => new Date(b.date) - new Date(a.date));
  draw(items.map((c, i) => { const p = byKey[c.post] || byKey['posts/' + c.post] || null;
    return `<div class="crow"><span class="avatar" style="width:40px;height:40px">${esc((c.author || '?')[0].toUpperCase())}</span><div class="cb2"><div class="who">${esc(c.author || 'Anonymous')}</div>
      <div class="meta">on ${p ? `<a href="#edit/${encodeURIComponent(p.f)}">${esc(p.t)}</a>` : esc(c.post)} · ${esc(new Date(c.date).toLocaleString())}</div><div class="txt">${esc(plainText(c.body || ''))}</div></div>
      <button class="ib" data-del="${i}" title="Remove">${ic('delete')}</button></div>`; }).join('') || '<div class="empty">No comments</div>');
  $$('[data-del]').forEach(b => b.onclick = async () => {
    const c = items[+b.dataset.del];
    if (!await confirmBox('Remove this comment?', 'Remove')) return;
    data[c.post] = data[c.post].filter(x => x.id !== c.id); if (!data[c.post].length) delete data[c.post];
    try { await commit([{ path: 'data/comments.json', text: JSON.stringify(data, null, 1) + '\n' }], 'Comments: remove a comment'); snack('Comment removed'); commentsView(); } catch (e) { snack('Could not save: ' + e.message); }
  });
}
