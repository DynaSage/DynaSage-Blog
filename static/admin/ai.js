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

/* Brand marks (Simple Icons, CC0) for the Add-provider picker. Monochrome, inherit theme text colour.
   Providers without an official mark (Groq, Cohere, SambaNova, Cerebras, custom) fall back to a monogram tile. */
const AIICON = {
  openai: '<path d="M22.2819 9.8211a5.9847 5.9847 0 0 0-.5157-4.9108 6.0462 6.0462 0 0 0-6.5098-2.9A6.0651 6.0651 0 0 0 4.9807 4.1818a5.9847 5.9847 0 0 0-3.9977 2.9 6.0462 6.0462 0 0 0 .7427 7.0966 5.98 5.98 0 0 0 .511 4.9107 6.051 6.051 0 0 0 6.5146 2.9001A5.9847 5.9847 0 0 0 13.2599 24a6.0557 6.0557 0 0 0 5.7718-4.2058 5.9894 5.9894 0 0 0 3.9977-2.9001 6.0557 6.0557 0 0 0-.7475-7.0729zm-9.022 12.6081a4.4755 4.4755 0 0 1-2.8764-1.0408l.1419-.0804 4.7783-2.7582a.7948.7948 0 0 0 .3927-.6813v-6.7369l2.02 1.1686a.071.071 0 0 1 .038.052v5.5826a4.504 4.504 0 0 1-4.4945 4.4944zm-9.6607-4.1254a4.4708 4.4708 0 0 1-.5346-3.0137l.142.0852 4.783 2.7582a.7712.7712 0 0 0 .7806 0l5.8428-3.3685v2.3324a.0804.0804 0 0 1-.0332.0615L9.74 19.9502a4.4992 4.4992 0 0 1-6.1408-1.6464zM2.3408 7.8956a4.485 4.485 0 0 1 2.3655-1.9728V11.6a.7664.7664 0 0 0 .3879.6765l5.8144 3.3543-2.0201 1.1685a.0757.0757 0 0 1-.071 0l-4.8303-2.7865A4.504 4.504 0 0 1 2.3408 7.872zm16.5963 3.8558L13.1038 8.364 15.1192 7.2a.0757.0757 0 0 1 .071 0l4.8303 2.7913a4.4944 4.4944 0 0 1-.6765 8.1042v-5.6772a.79.79 0 0 0-.407-.667zm2.0107-3.0231l-.142-.0852-4.7735-2.7818a.7759.7759 0 0 0-.7854 0L9.409 9.2297V6.8974a.0662.0662 0 0 1 .0284-.0615l4.8303-2.7866a4.4992 4.4992 0 0 1 6.6802 4.66zM8.3065 12.863l-2.02-1.1638a.0804.0804 0 0 1-.038-.0567V6.0742a4.4992 4.4992 0 0 1 7.3757-3.4537l-.142.0805L8.704 5.459a.7948.7948 0 0 0-.3927.6813zm1.0976-2.3654l2.602-1.4998 2.6069 1.4998v2.9994l-2.5974 1.4997-2.6067-1.4997Z"/>',
  claude: '<path d="m4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z"/>',
  gemini: '<path d="M11.04 19.32Q12 21.51 12 24q0-2.49.93-4.68.96-2.19 2.58-3.81t3.81-2.55Q21.51 12 24 12q-2.49 0-4.68-.93a12.3 12.3 0 0 1-3.81-2.58 12.3 12.3 0 0 1-2.58-3.81Q12 2.49 12 0q0 2.49-.96 4.68-.93 2.19-2.55 3.81a12.3 12.3 0 0 1-3.81 2.58Q2.49 12 0 12q2.49 0 4.68.96 2.19.93 3.81 2.55t2.55 3.81"/>',
  mistral: '<path d="M17.143 3.429v3.428h-3.429v3.429h-3.428V6.857H6.857V3.43H3.43v13.714H0v3.428h10.286v-3.428H6.857v-3.429h3.429v3.429h3.429v-3.429h3.428v3.429h-3.428v3.428H24v-3.428h-3.43V3.429z"/>',
  deepseek: '<path d="M23.748 4.651c-.254-.124-.364.113-.512.233-.051.04-.094.09-.137.137-.372.397-.806.657-1.373.626-.829-.046-1.537.214-2.163.848-.133-.782-.575-1.248-1.247-1.548-.352-.155-.708-.311-.955-.65-.172-.24-.219-.509-.305-.774-.055-.16-.11-.323-.293-.35-.2-.031-.278.136-.356.276-.313.572-.434 1.202-.422 1.84.027 1.436.633 2.58 1.838 3.393.137.094.172.187.129.323-.082.28-.18.553-.266.833-.055.179-.137.218-.328.14a5.5 5.5 0 0 1-1.737-1.179c-.857-.828-1.631-1.743-2.597-2.46a12 12 0 0 0-.689-.47c-.985-.957.13-1.743.387-1.836.27-.098.094-.433-.778-.428-.872.003-1.67.295-2.687.685a3 3 0 0 1-.465.136 9.6 9.6 0 0 0-2.883-.101c-1.885.21-3.39 1.1-4.497 2.622C.082 8.776-.231 10.854.152 13.02c.403 2.284 1.568 4.175 3.36 5.653 1.857 1.533 3.997 2.284 6.438 2.14 1.482-.085 3.132-.284 4.994-1.86.47.234.962.328 1.78.398.629.058 1.235-.031 1.705-.129.735-.155.684-.836.418-.961-2.155-1.004-1.682-.595-2.112-.926 1.095-1.295 2.768-3.598 3.284-6.733.05-.346.115-.834.108-1.114-.004-.171.035-.238.23-.257a4.2 4.2 0 0 0 1.545-.475c1.397-.763 1.96-2.016 2.093-3.517.02-.23-.004-.467-.247-.588M11.58 18.168c-2.088-1.642-3.101-2.183-3.52-2.16-.39.024-.32.472-.234.763.09.288.207.487.371.74.114.167.192.416-.113.603-.673.416-1.842-.14-1.897-.168-1.361-.801-2.5-1.86-3.301-3.306-.775-1.393-1.225-2.888-1.299-4.482-.02-.385.094-.522.477-.592a4.7 4.7 0 0 1 1.53-.038c2.131.311 3.946 1.264 5.467 2.774.868.86 1.525 1.887 2.202 2.89.72 1.066 1.494 2.082 2.48 2.915.348.291.626.513.892.677-.802.09-2.14.109-3.055-.615zm1.001-6.44a.306.306 0 0 1 .415-.287.3.3 0 0 1 .113.074.3.3 0 0 1 .086.214c0 .17-.136.307-.308.307a.303.303 0 0 1-.306-.307m3.11 1.596c-.2.081-.4.151-.591.16a1.25 1.25 0 0 1-.798-.254c-.274-.23-.47-.358-.551-.758a1.7 1.7 0 0 1 .015-.588c.07-.327-.007-.537-.238-.727-.188-.156-.426-.199-.689-.199a.6.6 0 0 1-.254-.078.253.253 0 0 1-.114-.358 1 1 0 0 1 .192-.21c.356-.202.767-.136 1.146.016.352.144.618.408 1.001.782.392.451.462.576.685.915.176.264.336.536.446.848.066.194-.02.353-.25.45"/>',
  openrouter: '<path d="M16.778 1.844v1.919q-.569-.026-1.138-.032-.708-.008-1.415.037c-1.93.126-4.023.728-6.149 2.237-2.911 2.066-2.731 1.95-4.14 2.75-.396.223-1.342.574-2.185.798-.841.225-1.753.333-1.751.333v4.229s.768.108 1.61.333c.842.224 1.789.575 2.185.799 1.41.798 1.228.683 4.14 2.75 2.126 1.509 4.22 2.11 6.148 2.236.88.058 1.716.041 2.555.005v1.918l7.222-4.168-7.222-4.17v2.176c-.86.038-1.611.065-2.278.021-1.364-.09-2.417-.357-3.979-1.465-2.244-1.593-2.866-2.027-3.68-2.508.889-.518 1.449-.906 3.822-2.59 1.56-1.109 2.614-1.377 3.978-1.466.667-.044 1.418-.017 2.278.02v2.176L24 6.014Z"/>',
  cloudflare: '<path d="M16.5088 16.8447c.1475-.5068.0908-.9707-.1553-1.3154-.2246-.3164-.6045-.499-1.0615-.5205l-8.6592-.1123a.1559.1559 0 0 1-.1333-.0713c-.0283-.042-.0351-.0986-.021-.1553.0278-.084.1123-.1484.2036-.1562l8.7359-.1123c1.0351-.0489 2.1601-.8868 2.5537-1.9136l.499-1.3013c.0215-.0561.0293-.1128.0147-.168-.5625-2.5463-2.835-4.4453-5.5499-4.4453-2.5039 0-4.6284 1.6177-5.3876 3.8614-.4927-.3658-1.1187-.5625-1.794-.499-1.2026.119-2.1665 1.083-2.2861 2.2856-.0283.31-.0069.6128.0635.894C1.5683 13.171 0 14.7754 0 16.752c0 .1748.0142.3515.0352.5273.0141.083.0844.1475.1689.1475h15.9814c.0909 0 .1758-.0645.2032-.1553l.12-.4268zm2.7568-5.5634c-.0771 0-.1611 0-.2383.0112-.0566 0-.1054.0415-.127.0976l-.3378 1.1744c-.1475.5068-.0918.9707.1543 1.3164.2256.3164.6055.498 1.0625.5195l1.8437.1133c.0557 0 .1055.0263.1329.0703.0283.043.0351.1074.0214.1562-.0283.084-.1132.1485-.204.1553l-1.921.1123c-1.041.0488-2.1582.8867-2.5527 1.914l-.1406.3585c-.0283.0713.0215.1416.0986.1416h6.5977c.0771 0 .1474-.0489.169-.126.1122-.4082.1757-.837.1757-1.2803 0-2.6025-2.125-4.727-4.7344-4.727"/>',
};
const aiIco = id => AIICON[id]
  ? `<div class="gico brand"><svg class="mi" viewBox="0 0 24 24" aria-hidden="true">${AIICON[id]}</svg></div>`
  : `<div class="gico letter">${esc(AI[id][0][0])}</div>`;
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
      body: Object.keys(AI).filter(x => !mine.includes(x)).map(x => `<div class="gpick" data-pick="${x}" role="button" tabindex="0">${aiIco(x)}<div><b>${esc(AI[x][0])}</b><span>${esc(AI[x][5])}</span></div></div>`).join(''),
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
