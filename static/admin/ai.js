/* Automation → AI providers. Keys are GitHub Actions secrets: they are sealed in the browser and sent only
   to GitHub, which never shows them again; a copy stays in this browser so they can be viewed. On/off, model and daily share are in automation/config.json.
   The same list is in automation/providers.py: keep them alike. */
'use strict';
/* id: [name, secret, default model, requests a day per key, where to get a key, what it costs (Add provider), note (its dialog)] */
const AI = {
  gemini: ['Google Gemini', 'GEMINI_API_KEY', 'gemini-2.5-flash', 200, 'https://aistudio.google.com/apikey', 'Free plan'],
  groq: ['Groq', 'GROQ_API_KEY', 'openai/gpt-oss-120b', 500, 'https://console.groq.com/keys', 'Free plan'],
  mistral: ['Mistral', 'MISTRAL_API_KEY', 'mistral-small-latest', 200, 'https://console.mistral.ai/api-keys', 'Free plan'],
  openrouter: ['OpenRouter', 'OPENROUTER_API_KEY', 'google/gemma-4-31b-it:free', 50, 'https://openrouter.ai/settings/keys', 'Free models', 'Use a model whose name ends in “:free”.'],
  cloudflare: ['Cloudflare Workers AI', 'CLOUDFLARE_AI_KEY', '@cf/meta/llama-3.3-70b-instruct-fp8-fast', 50, 'https://dash.cloudflare.com/profile/api-tokens', 'Free daily allowance', 'Make a token from the “Workers AI” template. The account ID is on the Workers AI page of the dashboard.'],
  sambanova: ['SambaNova', 'SAMBANOVA_API_KEY', 'Meta-Llama-3.3-70B-Instruct', 40, 'https://cloud.sambanova.ai/apis', 'Free plan'],
  cerebras: ['Cerebras', 'CEREBRAS_API_KEY', 'gpt-oss-120b', 100, 'https://cloud.cerebras.ai', '$5 trial credit', 'The free trial is a $5 credit. When it is used up, the others take over.'],
  cohere: ['Cohere', 'COHERE_API_KEY', 'command-r-08-2024', 30, 'https://dashboard.cohere.com/api-keys', 'Free for non-commercial use only', 'Cohere’s free trial keys are for non-commercial use only, so leave this off while the blog shows ads.'],
  openai: ['OpenAI', 'OPENAI_API_KEY', 'gpt-5-mini', 20, 'https://platform.openai.com/api-keys', 'Paid', 'Paid only: there is no free plan. Lower the requests a day to limit the cost.'],
  deepseek: ['DeepSeek', 'DEEPSEEK_API_KEY', 'deepseek-v4-flash', 20, 'https://platform.deepseek.com/api_keys', 'Paid', 'Paid only: there is no free plan. Lower the requests a day to limit the cost.'],
  claude: ['Claude (Anthropic)', 'ANTHROPIC_API_KEY', 'claude-haiku-5-5', 20, 'https://platform.claude.com/settings/keys', 'Paid', 'Paid only: there is no free plan. Lower the requests a day to limit the cost.'],
  custom: ['Other (OpenAI-compatible)', 'AI_API_KEY', '', 50, '', 'Any service with an OpenAI-style address', 'Any service with an OpenAI-style address.']
};
const AI_MAX_KEYS = 10;
const aiSecret = (id, n) => AI[id][1] + (n === 1 ? '' : '_' + n), aiUnit = (id, n) => (n === 1 ? id : id + '#' + n);
const aiSlots = (id, d) => [...Array(AI_MAX_KEYS)].map((_, i) => i + 1).filter(n => d.secrets && d.secrets.has(aiSecret(id, n)));
const aiToday = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
const aiUsed = (id, n, d) => { const u = d.usage[aiUnit(id, n)] || {}; return { n: u.day === aiToday() ? u.n : 0, until: u.until * 1000 > Date.now() ? new Date(u.until * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : '' }; };
/* this browser's copy of the keys it saved, kept like the GitHub token (logout removes it); not shown once the secret was changed elsewhere */
const AI_KEYS = 'dsadmin.aikeys';
const aiStore = () => (localStorage.getItem(TOKEN_KEY) ? localStorage : sessionStorage);
const aiCopies = () => { try { return JSON.parse(aiStore().getItem(AI_KEYS) || '{}'); } catch (e) { return {}; } };
function aiKeep(name, key) { const m = aiCopies(); if (key) m[name] = { key, at: Date.now() }; else delete m[name]; try { aiStore().setItem(AI_KEYS, JSON.stringify(m)); } catch (e) { /* full or blocked: the key just cannot be viewed */ } }
const aiCopy = (name, d) => { const x = aiCopies()[name], at = d.secrets && d.secrets.get(name); return x && !(at && Date.parse(at) > x.at + 300000) ? x.key : ''; };
/* names of the keys: {secret: name}. In a GitHub Actions variable, as the repository (and config.json) is public;
   without the permission for that, only in this browser */
const AI_NAMES = 'dsadmin.ainames';
const aiLocalNames = () => { try { return JSON.parse(localStorage.getItem(AI_NAMES) || '{}'); } catch (e) { return {}; } };
const aiLoadNames = () => gh(`${R()}/actions/variables/AI_KEY_NAMES`).then(v => JSON.parse(v.value)).catch(() => aiLocalNames());
/* changes: {secret: name or ''}. Reads the saved names first, so that another device's are kept */
async function aiSaveNames(changes) {
  const names = await aiLoadNames();
  Object.entries(changes).forEach(([k, n]) => { if (n) names[k] = n; else delete names[k]; });
  try { localStorage.setItem(AI_NAMES, JSON.stringify(names)); } catch (e) { /* the variable has them */ }
  const body = JSON.stringify({ name: 'AI_KEY_NAMES', value: JSON.stringify(names) });
  try { await gh(`${R()}/actions/variables/AI_KEY_NAMES`, { method: 'PATCH', body }); return true; } catch (e) { /* not there yet */ }
  try { await gh(`${R()}/actions/variables`, { method: 'POST', body }); return true; } catch (e) { return false; }
}
/* a row that opens and closes the part after it */
function aiFold(head, body, then) {
  head.onclick = () => { body.hidden = !body.hidden; head.setAttribute('aria-expanded', !body.hidden); if (then) then(!body.hidden); };
  head.onkeydown = e => { if (e.target === head && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); head.onclick(); } };
}
let aiOpen = false;
const aiSecretsPage = () => `https://github.com/${cfg.owner}/${cfg.repo}/settings/secrets/actions`;

/* what the page needs besides config.json: which secrets exist (null = the token may not look), today's use, the last test */
async function aiLoad() {
  const json = f => getFile(f).then(x => (x ? JSON.parse(x.text) : {})).catch(() => ({}));
  const [secrets, state, test, names] = await Promise.all([
    gh(`${R()}/actions/secrets?per_page=100`).then(j => new Map(j.secrets.map(s => [s.name, s.updated_at]))).catch(() => null), json('automation/state.json'), json('automation/providers.json'), aiLoadNames()]);
  return { secrets, names, usage: state.usage || {}, test };
}
/* settings from before there were several providers */
function aiMigrate(c) {
  if (!c.providers) {
    const id = c.provider === 'openai' ? 'custom' : 'gemini';
    c.providers = { [id]: { enabled: true } };
    if (c.model && c.model !== AI[id][2]) c.providers[id].model = c.model;
    if (id === 'custom' && c.openai_compatible_base_url) c.providers[id].base_url = c.openai_compatible_base_url;
  }
  delete c.provider; delete c.model; delete c.openai_compatible_base_url;
  return c.providers;
}
const aiLimit = (id, s) => parseInt(s.limit, 10) || AI[id][3];
/* the ones listed: with a key (or, when the token may not look, the ones that are set up) */
const aiMine = (c, d) => Object.keys(AI).filter(id => (d.secrets ? aiSlots(id, d).length : c.providers[id]));
const aiNum = n => n.toLocaleString('en-US');
function aiCard(c, d) {
  const P = aiMigrate(c), known = !!d.secrets, results = (d.test && d.test.results) || {}, mine = aiMine(c, d);
  const slotsOf = id => (known ? aiSlots(id, d) : [1]), on = mine.filter(id => P[id] && P[id].enabled);
  const keys = on.reduce((n, id) => n + slotsOf(id).length, 0), total = on.reduce((n, id) => n + slotsOf(id).length * aiLimit(id, P[id]), 0);
  const row = id => {
    const s = P[id] || {}, slots = slotsOf(id), bits = [!known ? 'Keys not checked' : slots.length === 1 ? '1 key' : slots.length + ' keys'], bad = [];
    if (s.enabled) {
      bits.push(`${aiNum(slots.reduce((n, x) => n + aiUsed(id, x, d).n, 0))} of ${aiNum(slots.length * aiLimit(id, s))} requests today`);
      const rest = slots.filter(x => aiUsed(id, x, d).until);
      if (rest.length) bits.push(slots.length > 1 ? `${rest.length} at the limit` : 'at its limit until ' + aiUsed(id, rest[0], d).until);
      const t = slots.map(n => [n, results[aiUnit(id, n)]]).filter(x => x[1]);
      t.filter(x => !x[1].ok).forEach(x => bad.push((slots.length > 1 ? (d.names[aiSecret(id, x[0])] || 'Key ' + x[0]) + ': ' : '') + x[1].message));
      if (t.length && !bad.length) bits.push(t.length > 1 ? 'tested, all work' : 'tested, works');
    }
    if (s.model) bits.push(s.model);
    return `<div class="sr" data-ai="${id}"><div class="txt"><div class="k">${esc(AI[id][0])}</div><div class="v">${esc(bits.join(' · '))}</div>${bad.map(m => `<div class="v bad">${esc(m)}</div>`).join('')}</div>${swHTML('ai-' + id, !!s.enabled)}</div>`;
  };
  const link = (attr, text, v) => `<div class="sr" ${attr}><div class="txt"><div class="k lnk">${text}</div>${v ? `<div class="v">${esc(v)}</div>` : ''}</div></div>`;
  return `<div id="aiCard"><div class="sr opens" data-ai-fold role="button" tabindex="0" aria-expanded="${aiOpen}"><div class="txt"><div class="k">AI providers</div><div class="v">${on.length ? `${keys} ${keys === 1 ? 'key' : 'keys'} from ${on.length} ${on.length === 1 ? 'provider' : 'providers'} · about ${aiNum(total)} requests a day` : mine.length ? 'All are off' : 'None yet'}</div></div>${ic('expand_more', 'chev')}</div>
    <div class="srsub"${aiOpen ? '' : ' hidden'}>
    ${mine.map(row).join('')}
    ${mine.length < Object.keys(AI).length ? link('data-ai-add', 'Add provider') : ''}
    ${link(`data-ai-test${mine.length ? '' : ' hidden'}`, 'Test providers', d.test && d.test.checked ? 'Last tested ' + new Date(d.test.checked).toLocaleString() : '')}
  </div></div>`;
}
function aiWire(c, d, saveConf) {
  const P = c.providers, set = (id, v) => { P[id] = Object.assign({}, P[id], v); };
  $$('[data-ai]').forEach(r => {
    const id = r.dataset.ai, sw = $('#ai-' + id);
    sw.onchange = () => {
      if (sw.checked && id === 'custom' && !(P[id] || {}).base_url) { sw.checked = false; snack('Add an address first'); return aiDialog(id, c, d, saveConf); }
      set(id, { enabled: sw.checked }); saveConf(`${sw.checked ? 'turn on' : 'turn off'} ${AI[id][0]}`);
    };
    r.onclick = e => { if (!e.target.closest('.sw')) aiDialog(id, c, d, saveConf); };
  });
  aiFold($('[data-ai-fold]'), $('#aiCard .srsub'), o => { aiOpen = o; });
  if ($('[data-ai-add]')) $('[data-ai-add]').onclick = async () => {
    const mine = aiMine(c, d);
    const id = await dialog({ title: 'Add provider',
      body: Object.keys(AI).filter(x => !mine.includes(x)).map(x => `<div class="gpick" data-pick="${x}" role="button" tabindex="0"><div class="gico letter">${esc(AI[x][0][0])}</div><div><b>${esc(AI[x][0])}</b><span>${esc(AI[x][5])}</span></div></div>`).join(''),
      actions: [{ label: 'Cancel', value: null }],
      onOpen: sc => $$('[data-pick]', sc).forEach(r => { r.onclick = () => sc._close(r.dataset.pick); r.onkeydown = e => { if (e.key === 'Enter') r.onclick(); }; }) });
    if (id) aiDialog(id, c, d, saveConf);
  };
  $('[data-ai-test]').onclick = aiTest;
}

/* one provider: its keys, model, daily share */
async function aiDialog(id, c, d, saveConf) {
  const [name, , model, limit, url, , note] = AI[id], s = (c.providers[id]) || {}, slots = aiSlots(id, d), results = (d.test && d.test.results) || {};
  const free = [...Array(AI_MAX_KEYS)].map((_, i) => i + 1).filter(n => !slots.includes(n));
  const copy = n => aiCopy(aiSecret(id, n), d), nm = n => d.names[aiSecret(id, n)] || '';
  let v = null;
  const keyRow = n => {
    const u = aiUsed(id, n, d), t = results[aiUnit(id, n)], bits = [`${aiNum(u.n)} of ${aiNum(aiLimit(id, s))} requests today`].concat(u.until ? 'at its limit until ' + u.until : [], t && t.ok ? 'tested, works' : []);
    return `<div class="frow" data-slot="${n}"><div class="cb2"><div class="who">${esc(nm(n) || 'Key ' + n)}</div><div class="meta">${esc(bits.join(' · '))}</div>${t && !t.ok ? `<div class="meta bad">${esc(t.message)}</div>` : ''}</div><button class="ib" type="button" data-edkey="${n}" aria-expanded="false" title="Edit">${ic('edit')}</button><button class="ib" type="button" data-rmkey="${n}" title="Remove">${ic('close')}</button></div>
      <div class="fedit" data-edit="${n}" hidden>${mfHTML('ain' + n, 'Name', nm(n))}${mfHTML('aie' + n, id === 'cloudflare' ? 'Account ID:token' : 'API key', copy(n), { type: 'password', hint: copy(n) ? '' : 'This key was not saved in this browser, so it cannot be shown. Enter a key to replace it.' })}</div>`;
  };
  const minus = `<button class="ib aiminus" type="button" title="Remove this field" aria-label="Remove this field">${ic('remove')}</button>`;
  const newRow = i => `<div class="ainew">${id === 'cloudflare' ? mfHTML('aia' + i, 'Account ID', '') : ''}${mfHTML('aik' + i, (slots.length ? 'New ' : '') + (id === 'cloudflare' ? 'API token' : 'API key'), '', { type: 'password', trail: minus })}</div>`;
  const pick = await dialog({ title: name,
    body: `<p class="dtxt">${note ? esc(note) + ' ' : ''}Keys are saved as GitHub secrets, with a copy in this browser so that you can view them.${url ? ` <a href="${url}" target="_blank" rel="noopener">Get a key</a>` : ''}</p>`
      + (slots.length ? `<div class="fold"><div class="fh" data-keys-fold role="button" tabindex="0" aria-expanded="false"><span>Stored keys (${slots.length})</span>${ic('expand_more', 'chev')}</div><div class="fb" hidden>${slots.map(keyRow).join('')}</div></div>` : '')
      + (id === 'custom' ? mfHTML('aiu', 'Address (ends in /v1)', s.base_url || '', { type: 'url' }) : '')
      + (!free.length ? `<p class="dtxt">This provider has the most keys it can have (${AI_MAX_KEYS}).</p>` : `<div class="ainews">${newRow(0)}</div>${addBtn('aimore', 'Add another key')}`)
      + mfHTML('aim', 'Model', s.model || '', { ph: model ? model + ' (default)' : '' })
      + mfHTML('ail', 'Requests a day for each key', String(aiLimit(id, s)), { type: 'number' }),
    actions: [{ label: 'Cancel', value: null }, { label: 'Save', value: 'save', acc: true, check: async sc => {
      const val = x => { const i = $('#' + x, sc); return i ? i.value.trim() : ''; };
      const rows = $$('.ainew', sc).map(el => ({ el, key: $('[id^=aik]', el).value.trim(), account: $('[id^=aia]', el) ? $('[id^=aia]', el).value.trim() : '' })).filter(r => r.key || r.account);
      v = { base: val('aiu').replace(/\/+$/, ''), model: val('aim'), limit: parseInt(val('ail'), 10), added: (v && v.added) || 0, names: (v && v.names) || {} };
      if (rows.some(r => /\s/.test(r.key + r.account))) { snack('Enter one key in each field, without spaces', 5000); return false; }
      if (id === 'cloudflare' && rows.some(r => !r.key || !r.account)) { snack('Enter both the account ID and the token'); return false; }
      if (id === 'custom' && !/^https:\/\//.test(v.base)) { snack('Enter an address that starts with https://'); return false; }
      if (id === 'custom' && !v.model) { snack('Enter a model'); return false; }
      if (!(v.limit > 0)) { snack('Enter how many requests a day'); return false; }
      const edits = slots.map(n => [n, val('aie' + n)]).filter(([n, k]) => k && k !== copy(n));
      if (edits.some(x => /\s/.test(x[1]))) { snack('Enter a key without spaces'); return false; }
      if (id === 'cloudflare' && edits.some(x => !/^[^:]+:.+/.test(x[1]))) { snack('Enter the account ID, a colon and the token', 5000); return false; }
      for (const [n, k] of edits) { if (!await aiPutSecret(aiSecret(id, n), k, id)) return false; v.added++; }
      slots.forEach(n => { if (val('ain' + n) !== nm(n)) v.names[aiSecret(id, n)] = val('ain' + n); else delete v.names[aiSecret(id, n)]; });
      for (const r of rows) {
        const slot = aiSecret(id, free[0]);
        if (!await aiPutSecret(slot, id === 'cloudflare' ? r.account + ':' + r.key : r.key, id)) return false; // the rows before it are saved and gone
        free.shift(); v.added++; r.el.remove();
      }
      return true;
    } }],
    onOpen: sc => {
      wireFields(sc);
      $$('input,textarea', sc).forEach(i => { i.autocomplete = i.type === 'password' ? 'new-password' : 'off'; i.spellcheck = false; });
      const wireRow = el => { $('[id^=aik]', el).autocomplete = 'new-password'; $('.aiminus', el).onclick = () => el.remove(); };
      $$('.ainew', sc).forEach(wireRow);
      let rowNo = 0; const more = $('#aimore', sc);
      if (more) more.onclick = () => {
        if ($$('.ainew', sc).length >= free.length) return snack(`Add at most ${free.length} more`, 5000, null, 'warn');
        const box = $('.ainews', sc); box.insertAdjacentHTML('beforeend', newRow(++rowNo));
        wireRow(box.lastElementChild); wireFields(box.lastElementChild); $('input', box.lastElementChild).focus();
      };
      const fold = $('[data-keys-fold]', sc); if (fold) aiFold(fold, $('.fb', sc));
      $$('[data-edkey]', sc).forEach(b => b.onclick = () => { const p = $(`[data-edit="${b.dataset.edkey}"]`, sc); p.hidden = !p.hidden; b.setAttribute('aria-expanded', !p.hidden); if (!p.hidden) $('input', p).focus(); });
      slots.forEach(n => { const i = $('#ain' + n, sc); i.addEventListener('input', () => { $(`[data-slot="${n}"] .who`, sc).textContent = i.value.trim() || 'Key ' + n; }); }); // shown right away, kept only on Save
      $$('[data-rmkey]', sc).forEach(b => b.onclick = async () => {
        const n = +b.dataset.rmkey;
        if (!await confirmBox(`Remove ${name} key ${nm(n) ? '“' + nm(n) + '”' : n}? The automation stops using it.`, 'Remove')) return;
        try { await gh(`${R()}/actions/secrets/${aiSecret(id, n)}`, { method: 'DELETE' }); } catch (e) { return snack('Could not remove the key: ' + e.message, 8000); }
        d.secrets.delete(aiSecret(id, n)); aiKeep(aiSecret(id, n), ''); if (nm(n)) await aiSaveNames({ [aiSecret(id, n)]: '' }); sc._close('removed');
      });
    } });
  const put = x => { const n = Object.assign({}, c.providers[id], x); Object.keys(n).forEach(k => { if (n[k] === '' || n[k] === undefined) delete n[k]; }); c.providers[id] = n; };
  if (pick === 'removed') {
    if (!aiSlots(id, d).length && s.enabled) { put({ enabled: false }); return saveConf('remove the ' + name + ' key'); }
    snack('Saved'); return automationView();
  }
  let named = false;
  if (v && Object.keys(v.names).length && (pick === 'save' || v.added)) {
    named = true;
    if (!await aiSaveNames(v.names)) setTimeout(() => snack('The names are kept in this browser only: the GitHub token has no “Variables: Read and write” permission.', 8000, null, 'warn'), 2500);
  }
  if (pick === 'save') {
    const before = JSON.stringify(c.providers[id] || {});
    put({ model: v.model === model ? '' : v.model, limit: v.limit === limit ? undefined : v.limit, ...(id === 'custom' ? { base_url: v.base } : {}), ...(v.added && !slots.length ? { enabled: true } : {}) });
    if (JSON.stringify(c.providers[id]) !== before) saveConf((v.added ? 'add ' : 'edit ') + name); else if (v.added || named) { snack('Saved'); automationView(); }
  } else if (v && v.added) automationView(); // some keys were saved before one failed
}

/* Save a secret. true when saved; otherwise says why, and how to add it on GitHub */
async function aiPutSecret(name, value, id) {
  try {
    if (!window.sealBox) await new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'sealbox.js?v=' + (document.querySelector('script[src*="ai.js"]').src.split('v=')[1] || ''); s.onload = ok; s.onerror = () => no(new Error('the page could not load')); document.head.appendChild(s); });
    const k = await gh(`${R()}/actions/secrets/public-key`);
    await gh(`${R()}/actions/secrets/${name}`, { method: 'PUT', body: JSON.stringify({ encrypted_value: window.sealBox(value, k.key), key_id: k.key_id }) });
    aiKeep(name, value);
    return true;
  } catch (e) {
    if (/not accessible|Not Found|403|admin rights/i.test(e.message)) infoDialog('Your GitHub token cannot save keys',
      `<p>Give the token the repository permission <b>Secrets: Read and write</b> on GitHub (Settings → Developer settings → Personal access tokens), then save again.</p><p>Or add the key on GitHub yourself: <a href="${aiSecretsPage()}/new" target="_blank" rel="noopener">new secret</a>, name <code>${name}</code> (more keys: <code>${AI[id][1]}_2</code> to <code>_${AI_MAX_KEYS}</code>)${id === 'cloudflare' ? ', value <code>account ID:token</code>' : ''}. Then turn the provider on here.</p>`);
    else snack('Could not save the key: ' + e.message, 8000);
    return false;
  }
}

/* A run of the workflow that only asks every provider for one word; its answer is automation/providers.json */
async function aiTest() {
  const read = () => getFile('automation/providers.json').then(f => (f ? JSON.parse(f.text).checked : '')).catch(() => '');
  const before = await read();
  try { await dispatch('automation.yml', { test: 'true' }); } catch (e) { return snack('Could not start the test: ' + e.message, 8000); }
  snack('Testing the providers, about a minute…', 0, null, 'busy');
  for (let i = 0; i < 24; i++) {
    await sleep(8000);
    const now = await read();
    if (now && now !== before) { if ($('#aiCard')) { await automationView(); snack('Test finished'); } else $$('.snack.k-busy').forEach(s => s.remove()); return; }
  }
  snack('The test is taking long. Look at Recent runs.', 8000, null, 'warn');
}
