/* Automation → Social posts: new posts go to Threads, X, Facebook and Instagram through Buffer
   (automation/social.py, .github/workflows/social.yml). One Buffer key per network, saved as a GitHub secret. */
'use strict';

/*              name, secret, caption used at first */
const SOC = { threads: ['Threads', 'BUFFER_THREADS', 'short'], x: ['X', 'BUFFER_X', 'short'], facebook: ['Facebook', 'BUFFER_FACEBOOK', 'short'], instagram: ['Instagram', 'BUFFER_INSTAGRAM', 'long'] };
const socConf = c => { const s = c.social = Object.assign({ on: false, since: '', posts: 'all', delay_min: 0, retries: 3, networks: {} }, c.social);
  for (const n in SOC) s.networks[n] = Object.assign({ on: false, since: '', caption: SOC[n][2], link: n !== 'instagram', image: true, channel: '' }, s.networks[n]); return s; };
const socKey = (n, ai) => !ai.secrets || ai.secrets.has(SOC[n][1]);
const socNow = () => new Date().toISOString().slice(0, 19) + 'Z';
const socDelay = m => (m ? `${m} minutes after the article is online` : 'Right away, once the article is online');

function socialCard(c, ai, d) {
  const s = socConf(c), acc = d.accounts || {}, on = Object.keys(SOC).filter(n => s.networks[n].on), rows = Object.entries(d.posts || {});
  const failed = rows.reduce((k, [, p]) => k + Object.keys(SOC).filter(n => (p[n] || {}).status === 'failed').length, 0);
  const net = n => {
    const o = s.networks[n], a = acc[n] || {}, has = socKey(n, ai), t = a.draft;
    const bits = !has ? ['Not set up: add its Buffer key'] : [a.ok ? a.name : a.message ? 'Key saved' : 'Account not checked yet', (o.caption === 'long' ? 'long' : 'short') + ' caption' + (o.link ? ' with link' : ''), ...(o.image ? [] : ['no image'])];
    const bad = !has ? [] : [a.ok === false && a.message && a.message[0].toUpperCase() + a.message.slice(1), a.paused && 'Its queue is paused in Buffer', t && !t.ok && 'Test failed: ' + t.message].filter(Boolean);
    return `<div class="sr" data-soc="${n}"><div class="txt"><div class="k">${SOC[n][0]}</div><div class="v">${esc(bits.join(' · '))}</div>${bad.map(m => `<div class="v bad">${esc(m)}</div>`).join('')}</div>${swHTML('soc-' + n, o.on)}</div>`;
  };
  const line = (f, p, n) => { const r = p[n]; if (!r) return '';
    const said = r.status === 'sent' ? (r.link ? `<a href="${esc(r.link)}" target="_blank" rel="noopener">sent</a>` : 'sent') + (r.n ? esc(` · ${r.n.views.toLocaleString()} views · ${r.n.likes} likes · ${r.n.replies} ${r.n.replies === 1 ? 'reply' : 'replies'}`) : '')
      : r.status === 'sending' ? (r.due && Date.parse(r.due) > Date.now() ? 'waiting until ' + esc(new Date(r.due).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })) : 'handed to Buffer') : esc(r.error || 'failed');
    return `<div class="meta${r.status === 'failed' ? ' bad' : ''}">${SOC[n][0]}: ${said}${r.status === 'failed' ? ` · <a href="#" data-soc-again="${n}" data-f="${esc(f)}">Try again</a>` : ''}</div>`; };
  return `<section class="scard" id="social"><h3>Social posts</h3>
    <div class="sr" data-soc-main><div class="txt"><div class="k">Share new posts</div><div class="v">${s.on ? (on.length ? 'On for ' + on.map(n => SOC[n][0]).join(', ') : 'On, but no network is switched on') : 'Off: nothing is shared from here'}</div></div>${swHTML('soc-on', s.on)}</div>
    ${Object.keys(SOC).map(net).join('')}
    <div class="sr" data-soc-set="delay"><div class="txt"><div class="k">When to post</div><div class="v">${socDelay(+s.delay_min)}</div></div></div>
    <div class="sr" data-soc-set="posts"><div class="txt"><div class="k">Which posts</div><div class="v">${s.posts === 'auto' ? 'Automated posts only' : 'Every new post, also the ones you write'}</div></div></div>
    <div class="sr" data-soc-set="retries"><div class="txt"><div class="k">If a post fails</div><div class="v">${+s.retries ? `Try again up to ${+s.retries} time${+s.retries > 1 ? 's' : ''}` : 'Do not try again'}</div></div></div>
    <div class="sr" data-soc-test><div class="txt"><div class="k lnk">Send a test</div><div class="v">Saves the newest post as a draft in each Buffer account. Nothing is published</div></div></div>
    <div class="sr opens" data-fold="social" role="button" tabindex="0" aria-expanded="${autoFold.social}"><div class="txt"><div class="k">History</div><div class="v${failed ? ' warn' : ''}">${rows.length ? `${rows.length} post${rows.length > 1 ? 's' : ''}${failed ? ` · ${failed} not sent` : ''}` : 'Nothing shared yet'}</div></div>${ic('expand_more', 'chev')}</div>
    <div class="srsub"${autoFold.social ? '' : ' hidden'}><div class="srbox">${rows.length ? `<table class="list runs"><tr><th>Published</th><th>Post</th><th>Shared</th></tr>
      ${rows.slice(0, 20).map(([f, p]) => `<tr><td data-label="Published">${esc(new Date(p.at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }))}</td><td data-label="Post"><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title)}</a></td><td data-label="Shared"><div>${Object.keys(SOC).map(n => line(f, p, n)).join('')}</div></td></tr>`).join('')}</table>`
      : '<p class="dtxt">Posts shared from here are listed with their link, views and any error.</p>'}</div></div>
  </section>`;
}

function socialWire(c, ai, d, saveConf) {
  const s = socConf(c), acc = d.accounts || {};
  /* only articles published after this moment are shared, so switching on never sends old ones */
  $('#soc-on').onchange = e => { s.on = e.target.checked; if (s.on) s.since = socNow(); saveConf('social posts ' + (s.on ? 'on' : 'off')); };
  $('[data-soc-main]').onclick = e => { if (!e.target.closest('.sw')) $('#soc-on').click(); };
  $$('[data-soc]').forEach(r => {
    const n = r.dataset.soc, o = s.networks[n], sw = $('#soc-' + n);
    sw.onchange = () => {
      if (sw.checked && !(socKey(n, ai) && (acc[n] || {}).ok)) { sw.checked = false; snack(socKey(n, ai) ? 'Its Buffer account must work first' : 'Add its Buffer key first', 4000, null, 'warn'); return socialDialog(n, c, ai, d, saveConf); }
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
    if (ai.secrets && !Object.keys(SOC).some(n => socKey(n, ai))) return snack('Add a Buffer key first', 4000, null, 'warn');
    if (await confirmBox('The newest post is saved as a draft in every Buffer account that has a key. Look at it in Buffer, then delete it there.', 'Send test', 'Send a test')) socialRun({ action: 'draft' }, 'Saving test drafts, about a minute…', x => { const bad = Object.keys(SOC).filter(n => (((x.accounts || {})[n] || {}).draft || {}).ok === false); return bad.length ? 'The test failed for ' + bad.map(n => SOC[n][0]).join(', ') : 'Test drafts are in Buffer'; });
  };
  $$('[data-soc-again]').forEach(b => b.onclick = e => { e.preventDefault(); const f = b.dataset.f, n = b.dataset.socAgain;
    socialRun({ action: 'retry', post: f, network: n }, 'Trying again, about a minute…', x => ((((x.posts || {})[f] || {})[n] || {}).status === 'failed' ? 'It failed again' : 'Shared on ' + SOC[n][0])); });
}

/* one network: its Buffer key, account and what goes into its posts */
async function socialDialog(n, c, ai, d, saveConf) {
  const o = socConf(c).networks[n], a = (d.accounts || {})[n] || {}, has = !!(ai.secrets && ai.secrets.has(SOC[n][1])), many = (a.choices || []).length > 1; let v = null;
  const ok = await dialog({ title: SOC[n][0], body: `<p class="dtxt">Use the key of the Buffer account that has your ${SOC[n][0]}: <a href="https://publish.buffer.com/settings/api" target="_blank" rel="noopener">Buffer → Settings → API</a>. When you create it, allow account, posts, assets (media) and insights. It is saved as a GitHub secret.</p>`
    + mfHTML('sk-key', 'Buffer key' + (has ? ' (saved, leave empty to keep)' : ''), '', { type: 'password' })
    + (many ? ctlHTML('sk-acc', 'Account to post to', `<select id="sk-acc"><option value="">Choose…</option>${a.choices.map(x => `<option value="${esc(x.id)}"${x.id === (o.channel || a.id) ? ' selected' : ''}>${esc(x.name)}</option>`).join('')}</select>`) : '')
    + '<p class="dtxt">Caption</p>' + radioHTML('sk-cap', 'short', 'Short, with a question', o.caption !== 'long') + radioHTML('sk-cap', 'long', 'Long, with the main points', o.caption === 'long')
    + `<div class="mrow"><span class="lbl">Add the article link</span>${swHTML('sk-link', o.link)}</div>`
    + (n === 'instagram' ? '' : `<div class="mrow"><span class="lbl">Add the social image</span>${swHTML('sk-img', o.image)}</div>`),
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
      v = { key: $('#sk-key', sc).value.trim(), caption: $('[name="sk-cap"]:checked', sc).value, link: $('#sk-link', sc).checked, image: n === 'instagram' || $('#sk-img', sc).checked, channel: many ? $('#sk-acc', sc).value : o.channel };
      if (v.key && (/\s/.test(v.key) || v.key.length < 16)) { snack('That does not look like a Buffer key', 4000, null, 'warn'); return false; }
      return true; } }], onOpen: wireFields });
  if (!ok) return;
  if (v.key && !(await aiPutSecret(SOC[n][1], v.key))) return;
  const check = v.key || v.channel !== o.channel;
  if (v.key) v.channel = ''; /* another account may have another list */
  const changed = ['caption', 'link', 'image', 'channel'].some(k => v[k] !== o[k]);
  Object.assign(o, { caption: v.caption, link: v.link, image: v.image, channel: v.channel });
  if (changed) await saveConf(SOC[n][0] + ' settings');
  if (check) socialRun({ action: 'check' }, 'Checking the Buffer account, about a minute…', x => { const r = (x.accounts || {})[n] || {}; return r.ok ? `${SOC[n][0]} posts to ${r.name}` : r.message || 'The account could not be read'; });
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
