/* Automation → Social posts: new posts go to Threads, X, Facebook and Instagram through Buffer
   (automation/social.py, .github/workflows/social.yml). There is one Buffer account per network. Each is connected
   once, to one Buffer app of ours, with "Allow" on Buffer's page; the workflow then renews that login by itself. */
'use strict';

/*              name, secret, caption used at first */
const SOC = { threads: ['Threads', 'BUFFER_THREADS', 'short'], x: ['TwitterX', 'BUFFER_X', 'short'], facebook: ['Facebook', 'BUFFER_FACEBOOK', 'short'], instagram: ['Instagram', 'BUFFER_INSTAGRAM', 'long'] };
/* fills in what is missing, in place: open dialogs and switches all hold the same object */
const socFill = (o, d) => { for (const k in d) if (!(k in o)) o[k] = d[k]; return o; };
const socConf = c => { const s = c.social = socFill(c.social || {}, { on: false, app: '', since: '', posts: 'all', delay_min: 0, retries: 3, networks: {} });
  for (const n in SOC) s.networks[n] = socFill(s.networks[n] || {}, { on: false, since: '', caption: SOC[n][2], link: n !== 'instagram', image: true, channel: '' }); return s; };
const socLogin = n => SOC[n][1].replace('_', '_LOGIN_');
const socKey = (n, ai) => !ai.secrets || ai.secrets.has(socLogin(n)) || ai.secrets.has(SOC[n][1]);
/* still on a Buffer key, which ends after a year at most, not on a login that renews itself */
const socOld = (n, ai) => !!ai.secrets && ai.secrets.has(SOC[n][1]) && !ai.secrets.has(socLogin(n));
const socNow = () => new Date().toISOString().slice(0, 19) + 'Z';
const socDelay = m => (m ? `${m} minutes after the article is online` : 'Right away, once the article is online');

function socialCard(c, ai, d) {
  const s = socConf(c), acc = d.accounts || {}, on = Object.keys(SOC).filter(n => s.networks[n].on);
  const all = Object.keys(SOC), wrong = n => { const a = acc[n] || {}, t = a.draft;
    return !socKey(n, ai) ? [] : [a.ok === false && a.message && a.message[0].toUpperCase() + a.message.slice(1), a.paused && 'Its queue is paused in Buffer', t && !t.ok && 'Test failed: ' + t.message].filter(Boolean); };
  const linked = all.filter(n => socKey(n, ai)).length, trouble = all.filter(n => wrong(n).length || (s.networks[n].on && !socKey(n, ai))).length;
  const net = n => {
    const o = s.networks[n], a = acc[n] || {}, has = socKey(n, ai), bad = wrong(n);
    const bits = !has ? ['Not connected'] : [a.ok ? a.name : a.message ? 'Connected' : 'Account not checked yet', (o.caption === 'long' ? 'long' : 'short') + ' caption' + (o.link ? ' with link' : ''), ...(o.image ? [] : ['no image']), ...(socOld(n, ai) ? ['uses a key that expires'] : [])];
    return `<div class="sr" data-soc="${n}"><div class="txt"><div class="k">${SOC[n][0]}</div><div class="v">${esc(bits.join(' · '))}</div>${bad.map(m => `<div class="v bad">${esc(m)}</div>`).join('')}</div>${swHTML('soc-' + n, o.on)}</div>`;
  };
  return `<section class="scard" id="social"><h3>Social posts</h3>
    <div class="sr" data-soc-app><div class="txt"><div class="k">Buffer app</div><div class="v">${s.app ? 'Set up' : 'Set this up first, once'}</div></div></div>
    <div class="sr" data-soc-main><div class="txt"><div class="k">Share new posts</div><div class="v">${s.on ? (on.length ? 'On for ' + on.map(n => SOC[n][0]).join(', ') : 'On, but no network is switched on') : 'Off: nothing is shared from here'}</div></div>${swHTML('soc-on', s.on)}</div>
    <div class="sr opens" data-fold="nets" role="button" tabindex="0" aria-expanded="${autoFold.nets}"><div class="txt"><div class="k">Social networks</div><div class="v${trouble ? ' warn' : ''}">${linked ? `${linked} of ${all.length} connected` : 'None connected yet'}${trouble ? ` · ${trouble} need${trouble > 1 ? '' : 's'} attention` : ''}</div></div>${ic('expand_more', 'chev')}</div>
    <div class="srsub"${autoFold.nets ? '' : ' hidden'}>${all.map(net).join('')}</div>
    <div class="sr" data-soc-set="delay"><div class="txt"><div class="k">When to post</div><div class="v">${socDelay(+s.delay_min)}</div></div></div>
    <div class="sr" data-soc-set="posts"><div class="txt"><div class="k">Which posts</div><div class="v">${s.posts === 'auto' ? 'Automated posts only' : 'Every new post, also the ones you write'}</div></div></div>
    <div class="sr" data-soc-set="retries"><div class="txt"><div class="k">If a post fails</div><div class="v">${+s.retries ? `Try again up to ${+s.retries} time${+s.retries > 1 ? 's' : ''}` : 'Do not try again'}</div></div></div>
    <div class="sr" data-soc-test><div class="txt"><div class="k lnk">Send a test</div><div class="v">Saves the newest post as a draft in each Buffer account. Nothing is published</div></div></div>
  </section>`;
}

/* what was shared where: shown in the History card */
function socialHistory(d) {
  const rows = Object.entries(d.posts || {});
  const failed = rows.reduce((k, [, p]) => k + Object.keys(SOC).filter(n => (p[n] || {}).status === 'failed').length, 0);
  const line = (f, p, n) => { const r = p[n]; if (!r) return '';
    const said = r.status === 'sent' ? (r.link ? `<a href="${esc(r.link)}" target="_blank" rel="noopener">sent</a>` : 'sent') + (r.n ? esc(` · ${r.n.views.toLocaleString()} views · ${r.n.likes} likes · ${r.n.replies} ${r.n.replies === 1 ? 'reply' : 'replies'}`) : '')
      : r.status === 'sending' ? (r.due && Date.parse(r.due) > Date.now() ? 'waiting until ' + esc(new Date(r.due).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })) : 'handed to Buffer') : esc(r.error || 'failed');
    return `<div class="meta${r.status === 'failed' ? ' bad' : ''}">${SOC[n][0]}: ${said}${r.status === 'failed' ? ` · <a href="#" data-soc-again="${n}" data-f="${esc(f)}">Try again</a>` : ''}</div>`; };
  return `<div class="sr opens" data-fold="social" role="button" tabindex="0" aria-expanded="${autoFold.social}"><div class="txt"><div class="k">Social posts</div><div class="v${failed ? ' warn' : ''}">${rows.length ? `${rows.length} post${rows.length > 1 ? 's' : ''}${failed ? ` · ${failed} not sent` : ''}` : 'Nothing shared yet'}</div></div>${ic('expand_more', 'chev')}</div>
    <div class="srsub"${autoFold.social ? '' : ' hidden'}><div class="srbox">${rows.length ? `<table class="list runs"><tr><th>Published</th><th>Post</th><th>Shared</th></tr>
      ${rows.slice(0, 20).map(([f, p]) => `<tr><td data-label="Published">${esc(new Date(p.at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }))}</td><td data-label="Post"><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title)}</a></td><td data-label="Shared"><div>${Object.keys(SOC).map(n => line(f, p, n)).join('')}</div></td></tr>`).join('')}</table>`
      : '<p class="dtxt">Posts shared from here are listed with their link and any error.</p>'}</div></div>`;
}

function socialWire(c, ai, d, saveConf) {
  const s = socConf(c), acc = d.accounts || {};
  /* only articles published after this moment are shared, so switching on never sends old ones */
  $('#soc-on').onchange = e => { s.on = e.target.checked; if (s.on) s.since = socNow(); saveConf('social posts ' + (s.on ? 'on' : 'off')); };
  $('[data-soc-app]').onclick = () => socialApp(c, ai, saveConf);
  $('[data-soc-main]').onclick = e => { if (!e.target.closest('.sw')) $('#soc-on').click(); };
  $$('[data-soc]').forEach(r => {
    const n = r.dataset.soc, o = s.networks[n], sw = $('#soc-' + n);
    sw.onchange = () => {
      if (sw.checked && !(socKey(n, ai) && (acc[n] || {}).ok)) { sw.checked = false; snack(socKey(n, ai) ? 'Its Buffer account must work first' : 'Connect it first', 4000, null, 'warn'); return socialDialog(n, c, ai, d, saveConf); }
      o.on = sw.checked; if (o.on) o.since = socNow(); saveConf(`${SOC[n][0]} ${o.on ? 'on' : 'off'}`);
    };
    r.onclick = e => { if (!e.target.closest('.sw')) socialDialog(n, c, ai, d, saveConf); };
  });
  $$('[data-soc-set]').forEach(r => r.onclick = async () => {
    const a = r.dataset.socSet;
    if (a === 'posts') { const v = await choiceDialog('Which posts', [['all', 'Every new post, also the ones you write'], ['auto', 'Automated posts only']], s.posts); if (v) { s.posts = v; saveConf('social posts: which'); } return; }
    const delay = a === 'delay', v = await textDialog(delay ? 'When to post' : 'If a post fails', String(delay ? s.delay_min : s.retries), { type: 'number', label: delay ? 'Minutes to wait' : 'Extra tries', intro: delay ? 'Minutes after the article is online. 0 posts right away.' : 'A failed post is tried again about every hour. 0 turns this off.',
      validate: x => (/^\d+$/.test(x.trim()) && +x <= (delay ? 1440 : 10) ? '' : `Enter a number from 0 to ${delay ? 1440 : 10}`) });
    if (v != null) { s[delay ? 'delay_min' : 'retries'] = +v; saveConf(delay ? 'social posts: delay' : 'social posts: tries'); }
  });
  $('[data-soc-test]').onclick = async () => {
    if (ai.secrets && !Object.keys(SOC).some(n => socKey(n, ai))) return snack('Connect a network first', 4000, null, 'warn');
    if (await confirmBox('The newest post is saved as a draft in every connected Buffer account. Look at it in Buffer, then delete it there.', 'Send test', 'Send a test')) socialRun({ action: 'draft' }, 'Saving test drafts, about a minute…', x => { const bad = Object.keys(SOC).filter(n => (((x.accounts || {})[n] || {}).draft || {}).ok === false); return bad.length ? 'The test failed for ' + bad.map(n => SOC[n][0]).join(', ') : 'Test drafts are in Buffer'; });
  };
  $$('[data-soc-again]').forEach(b => b.onclick = e => { e.preventDefault(); const f = b.dataset.f, n = b.dataset.socAgain;
    socialRun({ action: 'retry', post: f, network: n }, 'Trying again, about a minute…', x => ((((x.posts || {})[f] || {})[n] || {}).status === 'failed' ? 'It failed again' : 'Shared on ' + SOC[n][0])); });
  if (socBack) { const b = socBack; socBack = null; socialBack(b, ai); }
}

/* the Buffer app every network is connected to */
const socHome = () => location.origin + '/admin/';
async function socialApp(c, ai, saveConf, why) {
  const s = socConf(c), has = !!(ai.secrets && ai.secrets.has('BUFFER_APP_SECRET')); let v = null;
  const ok = await dialog({ title: 'Buffer app', body: `${why ? `<p class="dtxt">${esc(why)}</p>` : ''}<p class="dtxt">Make it once, in any one of your Buffer accounts: <a href="https://publish.buffer.com/settings/api" target="_blank" rel="noopener">Buffer → Settings → API</a> → App Clients → New Client. Choose <b>Private</b>, any name without the word Buffer, and allow account (read), posts (read, write) and assets (read, write). All your Buffer accounts can then connect to it.</p>`
    + mfHTML('sa-uri', 'Redirect address: copy this into Buffer', socHome()) + mfHTML('sa-id', 'Client ID', s.app)
    + mfHTML('sa-key', 'Client secret' + (has && !why ? ' (saved, leave empty to keep)' : ''), '', { type: 'password' }),
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
      v = { app: $('#sa-id', sc).value.trim(), key: $('#sa-key', sc).value.trim() };
      if (!/^[\w.-]{6,}$/.test(v.app)) { snack('Paste the client ID from Buffer', 4000, null, 'warn'); return false; }
      if (v.key ? /\s/.test(v.key) || v.key.length < 16 : !has || why) { snack('Paste the client secret from Buffer', 4000, null, 'warn'); return false; }
      return true; } }], onOpen: sc => { wireFields(sc); const u = $('#sa-uri', sc); u.readOnly = true; u.onfocus = () => u.select(); } });
  if (!ok || (v.key && !(await aiPutSecret('BUFFER_APP_SECRET', v.key)))) return false;
  if (v.key && ai.secrets) ai.secrets.set('BUFFER_APP_SECRET', new Date().toISOString());
  if (v.app !== s.app) { const old = s.app; s.app = v.app; s.who = me.login; /* named in the notice when a login ends */ if (!(await saveConf('Buffer app'))) { s.app = old; return false; } } else if (!why) automationView();
  return true;
}

/* Connect a network: over to Buffer's page and back here with a code, which is traded for a login. The login is
   sealed into a GitHub secret; nothing of it stays in this browser. */
const SOC_GO = 'dsadmin.buffer';
const socB64 = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const socRandom = () => socB64(crypto.getRandomValues(new Uint8Array(32)));
async function socialConnect(n, c, ai, saveConf) {
  const s = socConf(c);
  if (!ai.secrets) return snack('Your GitHub token cannot see the saved secrets. Give it the permission Secrets: Read and write', 8000, null, 'error');
  if (!s.app || !aiCopy('BUFFER_APP_SECRET', ai)) { if (!(await socialApp(c, ai, saveConf, s.app ? 'This browser does not have the client secret any more. Paste it again to connect.' : ''))) return; }
  const secret = aiCopy('BUFFER_APP_SECRET', ai);
  if (!secret) return snack('This browser could not keep the client secret. Allow it to store data, then try again', 8000, null, 'error');
  /* the key the workflow locks the renewed logins with; made once, a new one would end every login */
  if (!ai.secrets.has('SOCIAL_BOX_KEY')) {
    if (!(await aiPutSecret('SOCIAL_BOX_KEY', socRandom()))) return;
    aiKeep('SOCIAL_BOX_KEY', ''); ai.secrets.set('SOCIAL_BOX_KEY', new Date().toISOString());
  }
  const go = { n, state: socRandom(), verifier: socRandom(), app: s.app, secret, at: Date.now() };
  sessionStorage.setItem(SOC_GO, JSON.stringify(go));
  location.assign('https://auth.buffer.com/auth?' + new URLSearchParams({ client_id: s.app, redirect_uri: socHome(), response_type: 'code',
    scope: 'account:read posts:read posts:write assets:read assets:write offline_access', state: go.state, prompt: 'consent',
    code_challenge: socB64(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(go.verifier))), code_challenge_method: 'S256' }));
}

/* Back from Buffer: the code lives for about a minute, so it is traded at once, before the page has even loaded */
let socBack = (() => {
  const q = new URLSearchParams(location.search), state = q.get('state'); let go = null;
  if (!state || !(q.get('code') || q.get('error'))) return null;
  history.replaceState(null, '', location.pathname + '#automation'); autoFold.nets = true;
  try { go = JSON.parse(sessionStorage.getItem(SOC_GO)); sessionStorage.removeItem(SOC_GO); } catch (e) { /* none */ }
  if (!go || go.state !== state || Date.now() - go.at > 36e5) return { error: 'This connection was not started here. Press Connect again' };
  if (q.get('error')) return { n: go.n, error: q.get('error') === 'access_denied' ? 'Not connected: it was not allowed on Buffer’s page' : 'Buffer said: ' + (q.get('error_description') || q.get('error')).slice(0, 200) };
  const login = fetch('https://auth.buffer.com/token', { method: 'POST', body: new URLSearchParams({ client_id: go.app, client_secret: go.secret,
    grant_type: 'authorization_code', code: q.get('code'), redirect_uri: socHome(), code_verifier: go.verifier }) })
    .then(async r => { const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error === 'invalid_client' ? 'Buffer refused the app: check its client ID and secret' : 'Buffer said: ' + String(j.error_description || j.error || 'HTTP ' + r.status).slice(0, 200));
      if (!j.refresh_token) throw new Error('Buffer gave a login that cannot renew itself. Make sure the app is a Private client');
      return { login: JSON.stringify({ refresh: j.refresh_token, access: j.access_token, until: Math.floor(Date.now() / 1000) + (+j.expires_in || 3600) }) }; })
    .catch(e => ({ error: e.message === 'Failed to fetch' ? 'Buffer could not be reached. Press Connect again' : e.message }));
  return { n: go.n, login };
})();
async function socialBack(b, ai) {
  const r = b.error ? b : await b.login;
  if (r.error) return snack(r.error, 10000, null, 'error');
  if (!(await aiPutSecret(socLogin(b.n), r.login))) return;
  aiKeep(socLogin(b.n), ''); if (ai.secrets) ai.secrets.set(socLogin(b.n), new Date().toISOString());
  socialRun({ action: 'check' }, `${SOC[b.n][0]} is connected. Reading the account, about a minute…`, x => socChecked(b.n, x));
}
const socChecked = (n, x) => { const r = (x.accounts || {})[n] || {}; return r.ok ? `${SOC[n][0]} posts to ${r.name}` : r.message || 'The account could not be read'; };

/* one network: its connection, account and what goes into its posts */
async function socialDialog(n, c, ai, d, saveConf) {
  const o = socConf(c).networks[n], a = (d.accounts || {})[n] || {}, has = !!ai.secrets && socKey(n, ai), many = (a.choices || []).length > 1; let v = null;
  const read = sc => { v = { caption: $('[name="sk-cap"]:checked', sc).value, link: $('#sk-link', sc).checked, image: n === 'instagram' || $('#sk-img', sc).checked, channel: many ? $('#sk-acc', sc).value : o.channel }; return true; };
  const ok = await dialog({ title: SOC[n][0], body: `<p class="dtxt">${has ? `Connected${a.ok ? ' to ' + esc(a.name) : ''}. ${socOld(n, ai) ? `This uses a Buffer key, which expires. To never renew it by hand, sign in to <a href="https://publish.buffer.com" target="_blank" rel="noopener">Buffer</a> with this account, then press Connect.` : 'The login renews itself.'}` : `First sign in to <a href="https://publish.buffer.com" target="_blank" rel="noopener">Buffer</a> with the account that has your ${SOC[n][0]}. Then press Connect here, and Allow on Buffer’s page.`}</p>`
    + (many ? ctlHTML('sk-acc', 'Account to post to', `<select id="sk-acc"><option value="">Choose…</option>${a.choices.map(x => `<option value="${esc(x.id)}"${x.id === (o.channel || a.id) ? ' selected' : ''}>${esc(x.name)}</option>`).join('')}</select>`) : '')
    + '<p class="dtxt">Caption</p>' + radioHTML('sk-cap', 'short', 'Short, with a question', o.caption !== 'long') + radioHTML('sk-cap', 'long', 'Long, with the main points', o.caption === 'long')
    + `<div class="mrow"><span class="lbl">Add the article link</span>${swHTML('sk-link', o.link)}</div>`
    + (n === 'instagram' ? '' : `<div class="mrow"><span class="lbl">Add the social image</span>${swHTML('sk-img', o.image)}</div>`),
    actions: has ? [{ label: socOld(n, ai) ? 'Connect' : 'Connect again', value: 'connect', left: true, check: read }, { label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: read }]
      : [{ label: 'Cancel', value: false }, { label: 'Save', value: true, check: read }, { label: 'Connect', value: 'connect', acc: true, check: read }], onOpen: wireFields });
  if (!ok) return;
  const check = v.channel !== o.channel;
  if (ok === 'connect') v.channel = ''; /* another account may have another list */
  const changed = ['caption', 'link', 'image', 'channel'].some(k => v[k] !== o[k]);
  Object.assign(o, { caption: v.caption, link: v.link, image: v.image, channel: v.channel });
  if (changed) await saveConf(SOC[n][0] + ' settings');
  if (ok === 'connect') return socialConnect(n, c, ai, saveConf);
  if (check) socialRun({ action: 'check' }, 'Checking the Buffer account, about a minute…', x => socChecked(n, x));
}

/* Start the workflow and wait for its record (automation/social.json) to change */
async function socialRun(inputs, wait, done) {
  const read = () => getFile('automation/social.json').then(f => (f ? f.text : '')).catch(() => null), before = await read();
  try { await dispatch('social.yml', inputs); } catch (e) { return snack('Could not start: ' + e.message, 8000, null, 'error'); }
  snack(wait, 0, null, 'busy');
  for (let i = 0; i < 40; i++) {
    await sleep(6000);
    const t = await read();
    if (t && t !== before) { if ($('#social')) await automationView(); else $$('.snack.k-busy').forEach(s => s.remove()); snack(done(JSON.parse(t)), 8000); return; }
  }
  snack('It is taking long. Look at the Social posts workflow on GitHub.', 8000, null, 'warn');
}
