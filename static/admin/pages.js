/* Stats, Comments, Earnings, Theme, Reading List, Automation (+ staged release). */
'use strict';

/* ====================================================================== Stats (GoatCounter numbers, fetched hourly by the deploy) */
function postCountsHTML(idx) {
  const posts = idx.filter(x => x.k === 'post'), c = s => posts.filter(x => x.s === s).length;
  const byMonth = {}; posts.filter(x => x.s === 'published').forEach(x => { const k = (x.d || '').slice(0, 7); if (k) byMonth[k] = (byMonth[k] || 0) + 1; });
  const months = Object.keys(byMonth).sort().slice(-12), max = Math.max(1, ...months.map(m => byMonth[m]));
  const ml = m => MON[+m.slice(5) - 1] + (m.slice(5) === '01' ? ' ' + m.slice(0, 4) : '');
  return `<div class="card"><h3>Posts</h3><div class="kgrid">${[['Published', c('published')], ['Drafts', c('draft')], ['Scheduled', c('scheduled')], ['Hidden', c('hidden')], ['Trash', c('trash')], ['Pages', idx.filter(x => x.k === 'page' && x.s !== 'trash').length]]
      .map(k => `<div class="k"><span>${k[0]}</span><b>${k[1].toLocaleString()}</b></div>`).join('')}</div>
    <div style="color:var(--muted);font-size:13px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;margin-top:22px">Published per month</div>
    <div class="chart" style="height:150px">${months.map(m => `<div title="${ml(m)}: ${byMonth[m]} posts"><i style="height:${Math.max(2, Math.round(byMonth[m] / max * 140))}px"></i></div>`).join('')}</div>
    <div class="chart-x">${months.map(m => `<span>${ml(m)}</span>`).join('')}</div></div>`;
}
async function statsView() {
  loading();
  const [stats, idx] = await Promise.all([loadStats(), loadIndex()]);
  const range = view.srange || '30';
  const RANGES = [['7', 'Last 7 days'], ['30', 'Last 30 days'], ['90', 'Last 90 days']];
  if (!stats) {
    shell(`<div class="pg"><h1>Stats</h1><div class="card"><h3>Views</h3><p style="color:var(--text2);font-size:15px;line-height:23px;margin:0">Visitor numbers come from GoatCounter and appear after the next site build once the
      <b>GOATCOUNTER_API_KEY</b> secret is set (GitHub → repository → Settings → Secrets and variables → Actions). The site rebuilds every hour.</p></div>${postCountsHTML(idx)}</div>`);
    return;
  }
  const R0 = stats.ranges[range] || {};
  const daily = R0.daily || [], sum = a => a.reduce((n, x) => n + x, 0);
  const fmt = d => { const x = new Date(d + 'T00:00'); return MON[x.getMonth()] + ' ' + x.getDate(); };
  const num = n => (n || 0).toLocaleString();
  const mins = Math.max(0, Math.round((Date.now() - new Date(stats.updated)) / 60000));
  const ago = mins < 60 ? `${mins} min ago` : mins < 2880 ? `${Math.round(mins / 60)} h ago` : `${Math.round(mins / 1440)} days ago`;
  const byUrl = {}; idx.forEach(x => { byUrl[x.u] = x; });
  const posts = Object.entries(stats.views || {}).filter(([u]) => byUrl[u]).sort((a, b) => b[1] - a[1]).slice(0, 10);

  /* headline numbers */
  const n = daily.map(d => d.n), last = n[n.length - 1] || 0, best = daily.reduce((m, d) => d.n > m.n ? d : m, { n: 0 });
  const prev = R0.previous || 0, diff = prev ? Math.round((R0.total - prev) / prev * 100) : null;
  const avg = daily.length ? (R0.total || 0) / daily.length : 0;
  const kpis = [['Views', num(R0.total), diff === null ? '' : `<em class="${diff < 0 ? 'down' : 'up'}" title="${num(prev)} views in the ${range} days before">${ic(diff < 0 ? 'expand_more' : 'expand_less')}${num(Math.abs(diff))}%</em>`],
    ['Today', num(last)], ['Yesterday', num(n[n.length - 2])], ['Daily average', avg >= 10 ? num(Math.round(avg)) : avg.toFixed(1).replace(/\.0$/, '')],
    ['Best day', num(best.n), best.day ? `<em>${esc(fmt(best.day))}</em>` : '']];

  const chart = (vals, label, h, cls) => { const m = Math.max(1, ...vals); return `<div class="chart${cls ? ' ' + cls : ''}" style="height:${h}px">${vals.map((v, i) => `<div title="${esc(label(i))}: ${num(v)} view${v === 1 ? '' : 's'}"><i style="height:${v ? Math.max(2, Math.round(v / m * (h - 10))) : 0}px"></i></div>`).join('')}</div>`; };
  const every = Math.ceil(daily.length / 8);
  const hr = h => (h % 12 || 12) + (h < 12 ? ' AM' : ' PM');
  const WD = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], week = WD.map(() => 0);
  daily.forEach(d => { week[(new Date(d.day + 'T00:00').getDay() + 6) % 7] += d.n; });

  /* a ranked card: share bar, count and %, and rows that open to show their details */
  const rank = (title, icon, items, o = {}) => {
    items = items || [];
    const total = sum(items.map(r => r.count)) + (o.more || 0), top = Math.max(1, ...items.map(r => r.count));
    const line = (r, cell) => `<span class="rk-n">${cell(r)}</span><b>${num(r.count)}</b>${o.share === false ? '' : `<span class="rk-p">${total ? Math.round(r.count / total * 100) : 0}%</span>`}`;
    const cell = o.cell || (r => esc(r.name || '(unknown)'));
    const row = r => {
      const bar = `<i style="width:${Math.max(1, Math.round(r.count / top * 100))}%"></i>`;
      if (!r.sub || !r.sub.length) return `<div class="rk">${bar}${line(r, cell)}<span class="rk-x"></span></div>`;
      const sc = o.subCell || (s => esc(s.name || '(unknown)'));
      return `<details><summary class="rk">${bar}${line(r, cell)}<span class="rk-x">${ic('expand_more')}</span></summary><div class="rk-sub">${o.subTitle ? `<small>${o.subTitle}</small>` : ''}${r.sub.map(s => `<div><span>${sc(s)}</span><b>${num(s.count)}</b></div>`).join('')}</div></details>`;
    };
    return `<div class="card rank"><h3>${ic(icon)}${title}</h3>${items.length ? items.map(row).join('') + (o.more ? `<div class="rk rest"><span class="rk-n">Others</span><b>${num(o.more)}</b><span class="rk-p">${Math.round(o.more / total * 100)}%</span><span class="rk-x"></span></div>` : '') : `<p class="rk-none">${o.none || 'No data yet.'}</p>`}</div>`;
  };
  const more = R0.more || {};
  const pageName = path => { const x = byUrl[path.split('?')[0]]; return x ? x.t : path === '/' ? 'Home page' : path; };
  const pageLink = (path, title) => `<a href="${SITE}${esc(path)}" target="_blank" title="${esc(path)}">${esc(title || pageName(path))}</a>`;
  const direct = s => esc(s.name || 'Direct or unknown');

  shell(`<div class="pg">
    <div class="pghead"><h1>Stats</h1><span class="selm" id="srange">${RANGES.find(r => r[0] === range)[1]}${ic('arrow_drop_down')}</span></div>
    <div class="card"><div class="kgrid">${kpis.map(k => `<div class="k"><span>${k[0]}</span><b>${k[1]}${k[2] || ''}</b></div>`).join('')}</div>
      ${chart(n, i => fmt(daily[i].day), 180)}
      <div class="chart-x">${daily.map((d, i) => `<span>${i % every === 0 ? esc(fmt(d.day)) : ''}</span>`).join('')}</div></div>
    <div class="sgrid">
      ${(R0.hours || []).length === 24 ? `<div class="card"><h3>${ic('schedule')}Time of day</h3>${chart(R0.hours, i => hr(i) + ' to ' + hr((i + 1) % 24), 120, 'sm')}<div class="chart-x">${R0.hours.map((_, i) => `<span>${i % 6 === 0 ? hr(i) : ''}</span>`).join('')}</div>${stats.hoursZone ? `<p class="rk-note">${esc(stats.hoursZone.replace(/_/g, ' '))} time</p>` : ''}</div>` : ''}
      <div class="card"><h3>${ic('bar_chart')}Day of the week</h3>${chart(week, i => WD[i], 120, 'sm')}<div class="chart-x mid">${WD.map(d => `<span>${d}</span>`).join('')}</div></div>
      ${rank('Pages', 'article', R0.hits, { share: false, cell: r => pageLink(r.path, (byUrl[r.path] || {}).t || r.title), subTitle: 'Where visitors came from', subCell: direct })}
      ${rank('Posts (all time)', 'trending_up', posts.map(([u, c]) => ({ u, count: c })), { share: false, cell: r => `<a href="#edit/${encodeURIComponent(byUrl[r.u].f)}">${esc(byUrl[r.u].t)}</a>` })}
      ${rank('Traffic sources', 'link', R0.refs, { more: more.refs, cell: direct, subTitle: 'Pages it led to', subCell: s => pageLink(s.name) })}
      ${rank('Campaigns', 'rocket_launch', R0.campaigns, { more: more.campaigns, subTitle: 'Sources', subCell: direct, none: 'No data yet. Visits from links that end in <code>?utm_campaign=name</code> appear here.' })}
      ${rank('Locations', 'public', R0.locs, { more: more.locs, subTitle: 'Regions' })}
      ${rank('Languages', 'language', R0.languages, { more: more.languages })}
      ${rank('Browsers', 'web', R0.browsers, { more: more.browsers, subTitle: 'Versions' })}
      ${rank('Operating systems', 'apps', R0.systems, { more: more.systems, subTitle: 'Versions' })}
      ${rank('Devices', 'devices', R0.sizes, { subTitle: 'Screen widths', subCell: s => esc(s.name.replace(/[↔︎]/g, '').trim()) })}
      ${rank('Events', 'bookmark', R0.events, { share: false, none: 'No data yet. Clicks tracked with GoatCounter events appear here.' })}
    </div>
    ${postCountsHTML(idx)}
    <p style="color:var(--muted);font-size:13px">Updated ${ago} · from <a href="https://${esc(stats.site)}.goatcounter.com" target="_blank">GoatCounter</a></p></div>`);
  $('#srange').onclick = e => menu(e.currentTarget, RANGES.map(r => ({ label: r[1], value: r[0], on: r[0] === range })), v => { view.srange = v; statsView(); }, { alignRight: true });
}

/* ====================================================================== Earnings (AdSense) */
async function earningsView() {
  loading();
  const h = await getFile('hugo.toml');
  const client = tomlGet(h.text, 'adsenseClient', 'params') || '';
  shell(`<div class="pg"><h1>Earnings</h1>
    <div class="set in"><section class="scard"><h3>AdSense</h3>
        <div class="sr static"><div class="txt"><div class="k">Account</div><div class="v">${client ? esc(client.replace(/^ca-/, '')) : 'Not connected'}</div></div></div>
        <div class="sr" id="adEdit"><div class="txt"><div class="k">AdSense publisher ID</div><div class="v">${esc(client || 'Add your publisher ID')}</div></div></div>
        <div class="sr static"><div class="txt"><div class="k">Auto ads</div><div class="v">${client ? 'On: the theme loads AdSense auto ads on every page, as on Blogger. Clear the publisher ID to turn them off.' : 'Off: add your publisher ID to turn them on.'}</div></div></div>
        <div class="sr" id="adGo"><div class="txt"><div class="k lnk">Go to AdSense</div></div></div></section></div></div>`);
  $('#adGo').onclick = () => window.open('https://adsense.google.com/', '_blank');
  $('#adEdit').onclick = async () => {
    const v = await textDialog('AdSense publisher ID', client, { ph: 'ca-pub-0000000000000000', validate: x => x && !/^ca-pub-\d+$/.test(x.trim()) ? 'The ID looks like ca-pub-0000000000000000' : '' });
    if (v == null) return;
    try { await commit([{ path: 'hugo.toml', text: tomlSet(h.text, 'adsenseClient', v.trim(), 'params') }], 'Earnings: AdSense publisher ID'); snack('Saved'); earningsView(); } catch (e) { snack('Could not save: ' + e.message); }
  };
}

/* ====================================================================== Theme */
const THEME_FILES = [['Skin (CSS)', 'static/css/skin.css'], ['Custom CSS (Theme designer → Add CSS)', 'static/css/custom.css'], ['Head', 'layouts/_partials/head.html'], ['Page skeleton', 'layouts/baseof.html'],
  ['Header', 'layouts/_partials/blogger/header.html'], ['Post', 'layouts/_partials/blogger/post.html'], ['Sidebar', 'layouts/_partials/sidebar.html'], ['Menu', 'layouts/_partials/blogger/nav.html'], ['404 page', 'layouts/404.html'], ['Site configuration', 'hugo.toml']];
async function themeView() {
  const sub = (location.hash.split('/')[1] || '');
  if (sub === 'edit') return themeEditHTML();
  if (sub === 'customize') return themeDesigner();
  shell(`<div class="pg" style="max-width:1100px"><h1>My theme</h1>
    <div class="theme-card">
      <div class="theme-prev"><iframe src="/" title="Blog preview" loading="lazy" tabindex="-1"></iframe></div>
      <div class="theme-prev m"><iframe src="/" title="Mobile preview" loading="lazy" tabindex="-1"></iframe></div>
      <div style="min-width:220px"><div style="font-size:20px;margin-bottom:6px">Median UI</div><div style="color:var(--muted);margin-bottom:24px">Customized Blogger theme · dark mode</div>
        <div class="custbtn"><span id="custBtn">Customize</span><span id="custDd">${ic('arrow_drop_down')}</span></div></div>
    </div>
    <p style="color:var(--muted);font-size:14px;margin-top:32px">Other themes from the Blogger gallery are not available here: this blog's theme is the original one, converted for its new hosting.</p></div>`);
  $('#custBtn').onclick = () => { location.hash = 'theme/customize'; };
  $('#custDd').onclick = e => menu(e.currentTarget, [{ label: 'Backup', icon: 'cloud_upload', value: 'backup' }, { label: 'Restore', icon: 'refresh', value: 'restore' }, { label: 'Edit HTML', icon: 'code', value: 'edit' }, { label: 'Mobile settings', icon: 'settings', value: 'mobile' }], v => {
    if (v === 'edit') location.hash = 'theme/edit';
    if (v === 'mobile') (async () => {
      const S = await loadSettings(true), cur = S.mobileTheme === 'desktop' ? 'desktop' : 'mobile';
      const pick = await choiceDialog('Mobile settings', [['mobile', 'Mobile'], ['desktop', 'Desktop']], cur, 'The layout readers see on phones. Mobile adapts to the screen. Desktop shows the full desktop layout zoomed out, so its text is small.');
      if (!pick || pick === cur) return;
      try { await saveSettings({ mobileTheme: pick }, 'Theme: mobile settings ' + pick); snack('Saved'); } catch (e) { snack('Could not save: ' + e.message, 8000); }
    })();
    if (v === 'backup') window.open(`https://github.com/${cfg.owner}/${cfg.repo}/raw/${cfg.branch}/legacy/blogfiles/theme-layouts.xml`, '_blank');
    if (v === 'restore') infoDialog('Restore', 'The original Blogger theme file is kept at <code>legacy/blogfiles/theme-layouts.xml</code>. The blog\'s templates were made from it (the scripts are in <code>legacy/archive/blogger-import-tools/</code>); earlier versions of every theme file are in the repository history on GitHub.');
  }, { width: 220 });
}
async function themeDesigner() {
  loading();
  const S = await loadSettings(true);
  const custom = await getFile('static/css/custom.css');
  const accent = S.themeAccent || '#1abc9c';
  shell(`<div class="pg"><h1><a href="#theme" style="color:var(--muted)">Theme</a> › Customize</h1>
    <div class="card"><h3>Accent color</h3><div style="display:flex;gap:16px;align-items:center"><input type="color" id="tdAccent" value="${esc(accent)}" style="width:56px;height:40px;border:0;background:none;padding:0;cursor:pointer"><span style="color:var(--muted)">Links, buttons and highlights. The theme's original color is #1abc9c.</span></div></div>
    <div class="card"><h3>Advanced › Add CSS</h3>${mfHTML('tdCss', '', custom ? custom.text : '', { textarea: true, rows: 8, cls: 'mono', ph: '/* CSS added after the theme */' })}</div>
    <button class="fbtn" id="tdSave">${ic('save')}Save</button></div>`);
  wireFields($('#main'));
  $('#tdSave').onclick = async () => {
    const nc = $('#tdAccent').value.toLowerCase(), css = $('#tdCss').value;
    const changes = [];
    if (nc !== accent.toLowerCase()) { // the accent as #hex (the theme also has the near-identical #19bc9b) and inside rgba()
      const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
      const hexes = [accent].concat(/^#1[a9]bc9[bc]$/i.test(accent) ? ['#1abc9c', '#19bc9b'] : []);
      for (const path of ['skin', 'theme-extra', 'm3', 'read-aloud', 'w-html002-1', 'w-html5-1'].map(x => `static/css/${x}.css`)) {
        const f = await getFile(path); if (!f) continue;
        let t = f.text;
        hexes.forEach(h => { t = t.replace(new RegExp(h, 'gi'), nc).replace(new RegExp('rgba\\(\\s*' + rgb(h).join('\\s*,\\s*') + '\\s*,', 'g'), `rgba(${rgb(nc).join(',')},`); });
        if (t !== f.text) changes.push({ path, text: t });
      }
    }
    if (css !== (custom ? custom.text : '')) changes.push(css.trim() ? { path: 'static/css/custom.css', text: css } : { path: 'static/css/custom.css', delete: true });
    if (!changes.length) return snack('No changes');
    try { await saveSettings({ themeAccent: nc }, 'Theme designer: ' + changes.map(c => c.path).join(', '), changes); snack('Saved'); } catch (e) { snack('Could not save: ' + e.message, 8000); }
  };
}
async function themeEditHTML() {
  const fi = view.tfile || 0;
  loading();
  const f = await getFile(THEME_FILES[fi][1]);
  shell(`<div class="ed" style="height:calc(100vh - 60px)"><div class="etb">
      <span class="selm" id="tfSel">${esc(THEME_FILES[fi][0])}${ic('arrow_drop_down')}</span><span style="color:var(--muted);font-size:13px;margin-left:8px">${esc(THEME_FILES[fi][1])}</span>
      <span style="flex:1"></span><button class="ib" id="tfFmt" title="Search">${ic('search')}</button><button class="fbtn" id="tfSave" style="margin-left:8px">${ic('save')}Save</button></div>
    <div class="findbar" id="findbar" hidden><input id="fq" placeholder="Find"><button class="tbtn" id="fnext">Next</button><button class="ib" id="fclose">${ic('close')}</button></div>
    <div class="ed-scroll"><div class="code" id="code"><div class="hl" id="hl"></div><textarea id="htmlbox" spellcheck="false"></textarea></div></div></div>`);
  const ta = $('#htmlbox'), hl = $('#hl'); ta.value = f ? f.text : '';
  const draw = () => { const lines = ['']; for (const [cls, t] of hlTokens(ta.value)) t.split('\n').forEach((p, i) => { if (i) lines.push(''); if (p) lines[lines.length - 1] += cls ? `<span class="${cls}">${esc(p)}</span>` : esc(p); });
    hl.innerHTML = lines.map((l, i) => `<div class="l" data-n="${i + 1}">${l || '​'}</div>`).join(''); };
  draw(); let raf = 0; ta.oninput = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(draw); };
  const orig = ta.value;
  leaveGuard = async () => ta.value === orig || confirmBox('Discard your changes to this file?', 'Discard');
  $('#tfSel').onclick = e => menu(e.currentTarget, THEME_FILES.map((t, i) => ({ label: t[0], value: i, on: i === fi })), async v => { if (ta.value !== orig && !await confirmBox('Discard your changes to this file?', 'Discard')) return; leaveGuard = null; view.tfile = v; themeEditHTML(); }, { width: 320 });
  $('#tfFmt').onclick = () => { if ($('#findbar').hidden) slide($('#findbar'), true); $('#fq').focus(); };
  const findNext = () => { const q = $('#fq').value.toLowerCase(); if (!q) return; let i = ta.value.toLowerCase().indexOf(q, ta.selectionEnd); if (i < 0) i = ta.value.toLowerCase().indexOf(q); if (i < 0) return snack('No results');
    ta.focus(); ta.setSelectionRange(i, i + q.length); const ln = ta.value.slice(0, i).split('\n').length; const el = $(`.l[data-n="${ln}"]`, hl); if (el) el.scrollIntoView({ block: 'center' }); };
  $('#fnext').onclick = findNext; $('#fq').onkeydown = e => { if (e.key === 'Enter') findNext(); }; $('#fclose').onclick = () => slide($('#findbar'), false);
  $('#tfSave').onclick = async () => {
    if (ta.value === orig) return snack('No changes');
    try { await commit([{ path: THEME_FILES[fi][1], text: ta.value }], 'Theme: edit ' + THEME_FILES[fi][1]); leaveGuard = null; snack('Saved. If a template has an error the blog will not rebuild; you will see a message.', 6000); themeEditHTML(); }
    catch (e) { snack('Could not save: ' + e.message, 8000); }
  };
}

/* ====================================================================== Reading List */
async function readingView() {
  loading();
  const S = await loadSettings(true);
  const list = S.readingList || [];
  shell(`<div class="pg"><div class="pghead"><h1>Reading List</h1><button class="mbtn ico" id="rlAdd">${ic('add')}Add</button></div>
    ${list.length ? list.map((b, i) => `<div class="crow"><span class="avatar" style="width:40px;height:40px;background:var(--accent)">${esc((b.name || b.url)[0].toUpperCase())}</span><div class="cb2"><div class="who"><a href="${esc(b.url)}" target="_blank">${esc(b.name || b.url)}</a></div><div class="meta">${esc(b.url)}</div></div><button class="ib" data-rm="${i}" title="Unfollow">${ic('close')}</button></div>`).join('')
      : `<div class="empty">Blogs you follow will appear here.<br><br><button class="mbtn ico" id="rlAdd2">${ic('add')}Add a blog</button></div>`}</div>`);
  const add = async () => {
    let v = null;
    const ok = await dialog({ title: 'Add a blog to follow', body: mfHTML('rlu', 'Blog address', '', { type: 'url', ph: 'https://' }) + mfHTML('rln', 'Name (optional)', ''), actions: [{ label: 'Cancel', value: false }, { label: 'Follow', value: true, acc: true, check: sc => { v = { url: $('#rlu', sc).value.trim(), name: $('#rln', sc).value.trim() }; return /^https?:\/\//.test(v.url); } }], onOpen: wireFields });
    if (!ok) return; await saveSettings({ readingList: list.concat([v]) }, 'Reading list: follow ' + v.url); snack('Following'); readingView();
  };
  $('#rlAdd').onclick = add; if ($('#rlAdd2')) $('#rlAdd2').onclick = add;
  $$('[data-rm]').forEach(b => b.onclick = async () => { list.splice(+b.dataset.rm, 1); await saveSettings({ readingList: list }, 'Reading list: unfollow'); readingView(); });
}

/* ====================================================================== Automation (the one addition to Blogger) + staged release */
let rulesOpen = false; /* the folds stay open across a save (the view redraws) */
const autoFold = { feeds: false, runs: false, release: false, jump: false, social: false, nets: false }; /* jump: the apps menu asked for Staged release */
/* The Picture storage row: what goes to Blogger, and how the last test went (automation/blogger.py) */
function bloggerLine(c, ai) {
  const mode = c.blogger_pictures || 'own', t = ai.test && ai.test.blogger;
  if (mode === 'off') return 'Blogger is off: our own pictures are kept in the media repo, others are linked from where they live';
  const what = mode === 'all' ? 'Every lead picture goes to Blogger' : 'Our own pictures go to Blogger, others are linked from where they live';
  if (ai.secrets && !['BLOGGER_EMAIL', 'BLOGGER_BLOG', 'GMAIL_USER', 'GMAIL_APP_PASSWORD'].every(n => ai.secrets.has(n))) return 'Blogger is not set up yet: our own pictures are kept in the media repo';
  return what + (t ? (t.ok ? ' · last test worked' : ' · last test failed: ' + t.message) : ' · not tested yet (press Test providers below)');
}
/* The Drawn places row (automation/drawings.py) */
function drawnLine(c, ai) {
  const t = ai.test && ai.test.drawings;
  if (ai.secrets && !ai.secrets.has('CLOUDFLARE_AI_KEY') && !['CLOUDFLARE_ACCOUNT_ID', 'CLOUDFLARE_AI_TOKEN'].every(n => ai.secrets.has(n))) return 'No Cloudflare key yet: our pictures stand in front of a pattern';
  return 'An AI draws the place behind our pictures, such as a kitchen or a street, free on your Cloudflare account' + (t ? (t.ok ? ' · last test worked' : ' · last test failed: ' + t.message) : ' · not tested yet (press Test providers below)');
}
async function automationView() {
  loading();
  const [conf, runsF, ai, runs, idx, soc] = await Promise.all([getFile('automation/config.json'), getFile('automation/runs.json'), aiLoad(),
    gh(`${R()}/actions/workflows/automation.yml/runs?per_page=10`).catch(() => ({ workflow_runs: [] })), loadIndex(), getFile('automation/social.json').then(f => (f ? JSON.parse(f.text) : {})).catch(() => ({}))]);
  const c = conf ? JSON.parse(conf.text) : { feeds: [] };
  /* the kinds of post (config "pillars"): apps, ai, tools, alerts */
  const P = c.pillars && Object.keys(c.pillars).length ? c.pillars : null, PK = P ? Object.keys(P) : [];
  const pName = k => ({ apps: 'Open-source apps', ai: 'AI tools', tools: 'Tips and other tools', alerts: 'Security alerts' })[k] || k;
  /* apps straight from GitHub (config "github", automation/finds.py) */
  const G = Object.assign({ on: true, min_stars: 200, min_age_days: 60, platforms: ['android', 'windows', 'browser'], topics: [] }, c.github || {}), GP = { android: 'Android', windows: 'Windows', browser: 'browsers' };
  const log = runsF ? JSON.parse(runsF.text) : [];
  const queue = idx.filter(x => x.a && x.s === 'draft');
  const health = (() => {
    if (!log.length) return { k: '', t: 'No runs yet' };
    if (log[0].result === 'halted') { const mb = log[0].deployed_mb != null ? log[0].deployed_mb : log[0].size_mb;
      return { k: 'bad',
        t: 'Posting paused: the site is near its storage limit' + (mb != null ? ` (${Math.round(mb)} MB)` : '') }; }
    const lastPost = log.find(r => r.created > 0);
    const since = lastPost ? Math.round((Date.now() - new Date(lastPost.started)) / 36e5) : null;
    const fails = log.slice(0, 5).filter(r => r.result === 'failed' || r.result === 'stalled').length;
    const parts = [lastPost ? `Last post ${since < 1 ? 'under an hour' : since + 'h'} ago` : 'No posts yet'];
    if (fails) parts.push(`${fails} of the last 5 runs had a problem`);
    const bad = fails >= 3 || (lastPost && since > 48) || (!lastPost && log.length >= 3);
    const warn = !bad && (fails >= 1 || (lastPost && since > 26));
    return { k: bad ? 'bad' : warn ? 'warn' : 'ok', t: parts.join(' · ') };
  })();
  shell(`<div class="pg">
    <h1>Automation</h1>
    <div class="set in"><section class="scard"><h3>Blog posts</h3>
      <div class="sr" data-a="enabled"><div class="txt"><div class="k">Automation</div><div class="v">${P && G.on ? 'Reads the feeds below and GitHub' : 'Reads the feeds below'} on a schedule and writes posts with AI</div></div>${swHTML('a-enabled', !!c.enabled)}</div>
      <div class="sr" data-a="mode"><div class="txt"><div class="k">New posts</div><div class="v">${c.mode === 'publish' ? 'Publish automatically' : 'Save as drafts for review'}</div></div></div>
      <div class="sr" data-a="cap"><div class="txt"><div class="k">Posts per day (maximum)</div><div class="v">${esc(c.daily_cap)}</div></div></div>
      <div class="sr opens" data-fold="feeds" role="button" tabindex="0" aria-expanded="${autoFold.feeds}"><div class="txt"><div class="k">Feeds</div><div class="v">${c.feeds.filter(f => f.enabled).length} on · ${c.feeds.filter(f => !f.enabled).length} off</div></div>${ic('expand_more', 'chev')}</div>
      <div class="srsub"${autoFold.feeds ? '' : ' hidden'}>
      ${c.feeds.map((f, i) => [f, i]).sort((a, b) => !!b[0].enabled - !!a[0].enabled || a[1] - b[1]).map(([f, i]) => `<div class="sr" data-fedit="${i}"><div class="txt"><div class="k">${esc(f.name)}</div><div class="v url" title="${esc(f.url)}">${esc(f.url.replace(/^https?:\/\/(www\.)?/, ''))}</div><div class="v">${esc([P ? ((f.pillars || []).length ? 'For ' + f.pillars.map(pName).join(', ') : 'For every kind of post') : '', (f.labels || []).length ? 'Labels: ' + f.labels.join(', ') : ''].filter(Boolean).join(' · '))}</div>${f.reuse_allowed ? '' : '<div class="v warn">No republishing: short summaries with a link only</div>'}</div>${swHTML('feed-' + i, !!f.enabled)}<button class="ib" data-fdel="${i}" title="Remove">${ic('close')}</button></div>`).join('')}
      <div class="sr" id="fadd"><div class="txt"><div class="k lnk">Add feed</div></div></div>
      </div>
      ${P ? `<div id="rulesCard"><div class="sr opens" data-rules-fold role="button" tabindex="0" aria-expanded="${rulesOpen}"><div class="txt"><div class="k">Content rules</div><div class="v">Posting times, content mix, prompts, story score, lead picture, open-source apps and the never-post list</div></div>${ic('expand_more', 'chev')}</div>
      <div class="srsub"${rulesOpen ? '' : ' hidden'}>
      <div class="sr" data-a="times"><div class="txt"><div class="k">Posting times (IST)</div><div class="v">${esc((c.post_times || []).join(' · ') || 'Every 3 hours')}</div></div></div>
      <div class="sr" data-a="looks"><div class="txt"><div class="k">Quiet check (IST)</div><div class="v">${(c.look_times || []).length ? esc(c.look_times.join(' · ')) + ': reads and scores new stories, posts nothing' : 'Off'}</div></div></div>
      <div class="sr" data-a="mix"><div class="txt"><div class="k">Content mix</div><div class="v">${esc(PK.map(k => `${pName(k)} ${P[k].share || 0}%${P[k].max_per_day ? `, at most ${P[k].max_per_day} a day` : ''}`).join(' · '))}</div></div></div>
      <div class="sr" data-a="pillar"><div class="txt"><div class="k">What each kind of post covers</div><div class="v">${esc(PK.map(k => `${pName(k)} (${P[k].label || k})`).join(' · '))}: topics, image tag and how each is written</div></div></div>
      <div class="sr" data-a="screen"><div class="txt"><div class="k">Story picker prompt</div><div class="v">${esc(String(c.screen_prompt || '').slice(0, 90))}…</div></div></div>
      <div class="sr" data-a="prompt"><div class="txt"><div class="k">Rewrite prompt</div><div class="v">${esc(String(c.prompt || c.rewrite_prompt || '').slice(0, 90))}…</div></div></div>
      <div class="sr" data-a="score"><div class="txt"><div class="k">Story score (minimum)</div><div class="v">${esc(c.min_score || 6)} of 10: the story picker's guess at how likely people are to save or share it</div></div></div>
      <div class="sr" data-a="image"><div class="txt"><div class="k">Lead picture</div><div class="v">${c.own_pictures !== false ? 'Our own first: real screens of the app on a phone or laptop it runs on, or the moment the story is about, on a phone. A photo only if that does not work out' : `A photo of at least ${esc(c.image_min_width || 1600)} px, no watermark, checked by Gemini. Our own picture if none is good enough`} · ${c.picture_mark !== false ? 'with our round mark' : 'without our round mark'}</div></div></div>
      <div class="sr" data-a="drawn"><div class="txt"><div class="k">Drawn places</div><div class="v">${esc(drawnLine(c, ai))}</div></div></div>
      <div class="sr" data-a="search"><div class="txt"><div class="k">Picture search</div><div class="v">${ai.secrets && ai.secrets.has('BRAVE_API_KEY') ? esc(`Brave Search key added · at most ${c.search_daily_max || 25} searches a day`) : 'No Brave Search key: only the feeds and official websites are searched'}</div></div></div>
      <div class="sr" data-a="store"><div class="txt"><div class="k">Picture storage</div><div class="v">${esc(bloggerLine(c, ai))}</div></div></div>
      <div class="sr" data-a="tools"><div class="txt"><div class="k">Open-source apps</div><div class="v">${esc(G.on ? `Found on GitHub: ${Number(G.min_stars).toLocaleString()} to ${Number(c.max_stars || 10000).toLocaleString()} stars, for ${G.platforms.map(p => GP[p] || p).join(', ').replace(/, ([^,]*)$/, ' and $1')}` : `GitHub is not searched, only apps the feeds write about, up to ${Number(c.max_stars || 10000).toLocaleString()} stars`)}${(c.tool_allowlist || []).length ? esc(`, plus ${c.tool_allowlist.length} allowed bigger one${c.tool_allowlist.length > 1 ? 's' : ''}`) : ''}. Each is checked first and never posted twice</div></div></div>
      <div class="sr" data-a="never"><div class="txt"><div class="k">Never post</div><div class="v">${esc((c.never_patterns || []).length)} patterns: abuse tools, piracy, downloaders, crypto…</div></div></div>
      </div></div>` : `<div class="sr" data-a="prompt"><div class="txt"><div class="k">Rewrite prompt</div><div class="v">${esc(String(c.prompt || c.rewrite_prompt || '').slice(0, 90))}…</div></div></div>`}
      ${aiCard(c, ai)}
      <div class="sr" data-a="config"><div class="txt"><div class="k">All automation settings</div><div class="v">automation/config.json</div></div></div>
      <div class="sr" data-a="run"><div class="txt"><div class="k lnk">${P ? 'Post one now' : 'Run now'}</div>${P ? '<div class="v">Picks the best story waiting and posts it now, whatever the posting times</div>' : ''}</div></div>
    </section></div>
    ${queue.length || c.mode !== 'publish' ? `<hr class="sep">
    <div class="pghead sub"><h3>Review queue <span>(${queue.length})</span></h3>
      ${queue.length ? `<button class="mbtn" id="qAll">Select all</button><button class="mbtn" id="qApprove">Approve selected</button><button class="mbtn" id="qReject" style="color:var(--danger)">Reject selected</button>` : ''}</div>
    ${queue.slice(0, 100).map(x => `<div class="crow" style="align-items:center"><label class="radio pick"><input type="checkbox" class="qsel" data-f="${esc(x.f)}"></label><div class="cb2"><div class="who"><a href="#edit/${encodeURIComponent(x.f)}">${esc(x.t)}</a></div><div class="meta">${esc(shortDate(x.d))} · ${esc((x.l || []).join(', '))}</div></div>
      <div class="cacts"><button class="ib" data-q="publish" data-f="${esc(x.f)}" title="Approve and publish">${ic('send')}</button><button class="ib" data-q="purge" data-f="${esc(x.f)}" title="Reject">${ic('delete_forever')}</button></div></div>`).join('') || '<p style="color:var(--muted)">Nothing waiting for review.</p>'}` : ''}
    <div class="set in">
    ${socialCard(c, ai, soc)}
    <section class="scard" id="release"><h3>Staged release</h3>
      <div class="sr opens" data-fold="release" role="button" tabindex="0" aria-expanded="${autoFold.release}"><div class="txt"><div class="k">Publish, no-index or hide many posts at once</div><div class="v">A GitHub Action edits the files and makes one commit. Hidden posts are not built; they can be published again any time.</div></div>${ic('expand_more', 'chev')}</div>
      <div class="srsub"${autoFold.release ? '' : ' hidden'}><div class="srbox">
      ${ctlHTML('raction', 'Action', '<select id="raction"><option value="published">Publish (indexed)</option><option value="noindex">Publish with no-index</option><option value="hidden">Hide</option></select>')}
      ${ctlHTML('rfrom', 'Posts dated from (optional)', '<input type="datetime-local" id="rfrom">')}
      ${ctlHTML('rto', 'Posts dated until (optional)', '<input type="datetime-local" id="rto">')}
      ${mfHTML('rlabel', 'Only posts with this label (optional)', '')}${mfHTML('rlist', 'Only addresses listed in a repository file (optional)', '', { ph: 'automation/release-list.txt' })}
      ${mfHTML('rlimit', 'Maximum number of posts (newest first, 0 = no limit)', '0', { type: 'number' })}
      <div class="mrow"><span class="lbl">Dry run (only report what would change)</span>${swHTML('rdry', true)}</div>
      <button class="fbtn" id="rgo">${ic('rocket_launch')}Run</button></div></div>
    </section>
    <section class="scard"><h3>History</h3>
      <div class="sr opens" data-fold="runs" role="button" tabindex="0" aria-expanded="${autoFold.runs}"><div class="txt"><div class="k">Automation runs</div><div class="v ${health.k}">${esc(health.t)}</div></div>${ic('expand_more', 'chev')}</div>
      <div class="srsub"${autoFold.runs ? '' : ' hidden'}><div class="srbox">
    <table class="list runs"><tr><th>Started</th><th>Result</th><th>Posts</th><th>Errors</th></tr>
      ${log.slice(0, 15).map(r => { const errs = esc((r.errors || []).slice(0, 3).join('; ')); return `<tr><td data-label="Started">${esc(new Date(r.started).toLocaleString())}</td><td data-label="Result"><div>${esc(r.result)}${r.slot && r.slot !== 'legacy' ? ` <span style="color:var(--muted)">(${esc(r.slot)})</span>` : ''}${r.note ? `<div class="meta">${esc(r.note)}</div>` : ''}${(r.skipped_feeds || []).length ? `<div class="meta">${esc('Feed not read: ' + r.skipped_feeds.join('; '))}</div>` : ''}</div></td><td data-label="Posts">${r.created}${r.ai ? ` <span style="color:var(--muted)">(${esc(Object.entries(r.ai).map(([k, n]) => `${(AI[k] || [k])[0]} ${n}`).join(', '))})</span>` : ''}${r.pillars ? `<div class="meta">${esc(Object.keys(r.pillars).map(pName).join(', '))}</div>` : ''}</td><td data-label="Errors"${errs ? '' : ' class="empty"'}>${errs}</td></tr>`; }).join('') || '<tr><td colspan="4" style="color:var(--muted)">No runs yet</td></tr>'}</table>
    <p style="font-size:13px">${(runs.workflow_runs || []).slice(0, 5).map(r => `<a href="${r.html_url}" target="_blank">${esc(new Date(r.created_at).toLocaleString())}: ${esc(r.conclusion || r.status)}</a>`).join(' · ')}</p>
      </div></div>
      ${socialHistory(soc)}
    </section></div>
    </div>`);
  wireFields($('#main'));
  const saveConf = async (msg) => { try { await commit([{ path: 'automation/config.json', text: JSON.stringify(c, null, 2) + '\n' }], 'Automation: ' + msg); snack('Saved'); automationView(); return true; } catch (e) { snack('Could not save: ' + e.message); return false; } };
  aiWire(c, ai, saveConf);
  socialWire(c, ai, soc, saveConf);
  $$('[data-fold]').forEach(h => aiFold(h, h.nextElementSibling, o => { autoFold[h.dataset.fold] = o; }));
  if (autoFold.jump) { autoFold.jump = false; $('#release').scrollIntoView({ block: 'start' }); }
  if ($('[data-rules-fold]')) aiFold($('[data-rules-fold]'), $('#rulesCard .srsub'), o => { rulesOpen = o; });
  $('#a-enabled').onchange = e => { c.enabled = e.target.checked; saveConf(c.enabled ? 'turn on' : 'turn off'); };
  $$('[data-a]').forEach(r => r.onclick = async e => {
    if (e.target.closest('.sw')) return;
    const a = r.dataset.a;
    if (a === 'enabled') { $('#a-enabled').checked = !$('#a-enabled').checked; $('#a-enabled').onchange({ target: $('#a-enabled') }); }
    if (a === 'mode') { const v = await choiceDialog('New posts', [['review', 'Save as drafts for review'], ['publish', 'Publish automatically']], c.mode || 'review'); if (v) { c.mode = v; saveConf('mode ' + v); } }
    if (a === 'cap') { const v = await textDialog('Posts per day (maximum)', String(c.daily_cap), { type: 'number' }); if (v != null && parseInt(v, 10) >= 0) { c.daily_cap = parseInt(v, 10); saveConf('daily cap ' + v); } }
    const timesOk = x => (x.split(',').map(t => t.trim()).filter(Boolean).every(t => /^([01]?\d|2[0-3]):[0-5]\d$/.test(t)) ? '' : 'Use 24-hour times like 08:00, 15:30'),
      timesOf = v => [...new Set(v.split(',').map(t => t.trim()).filter(Boolean).map(t => t.padStart(5, '0')))].sort();
    if (a === 'looks') { const v = await textDialog('Quiet check (IST)', (c.look_times || []).join(', '), { ph: '22:00', intro: 'At these times (24-hour, separated by commas) the automation only reads the feeds and remembers the good stories. Nothing is posted. Some feeds let a story go after 10 hours, so without an evening check many are never seen. Leave empty to turn it off.', validate: timesOk });
      if (v != null) { c.look_times = timesOf(v); saveConf('quiet check ' + (c.look_times.join(' ') || 'off')); } }
    if (a === 'times') { const v = await textDialog('Posting times (IST)', (c.post_times || []).join(', '), { ph: '08:00, 12:30, 18:00', intro: 'One post at each time, in India time (24-hour, separated by commas). A time stays due for 2½ hours, so a late or failed run still posts.',
      validate: timesOk });
      if (v != null) { c.post_times = timesOf(v); saveConf('posting times ' + c.post_times.join(' ')); } }
    if (a === 'mix') { let out = null;
      const ok = await dialog({ title: 'Content mix', body: '<p class="dtxt">Share of posts for each kind, in percent (adds up to 100). Each posting time goes to the kind furthest behind its share over the last 20 posts. Most a day: 0 means no limit.</p>'
        + PK.map(k => `<div class="mfpair">${mfHTML('mx-' + k, pName(k) + ' (%)', String(P[k].share || 0), { type: 'number' })}${mfHTML('mm-' + k, 'Most a day', String(P[k].max_per_day || 0), { type: 'number' })}</div>`).join('')
        + (P.apps ? `<div class="mrow"><span class="lbl">Post one more app when nothing else is good enough</span>${swHTML('mx-fill', !!P.apps.fill)}</div>` : ''),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = Object.fromEntries(PK.map(k => [k, Math.max(0, parseInt($('#mx-' + k, sc).value, 10) || 0)]));
          const sum = Object.values(out).reduce((x, y) => x + y, 0);
          if (sum !== 100) { snack(`The shares add up to ${sum}%, not 100%`, 4000, null, 'warn'); return false; }
          out._max = Object.fromEntries(PK.map(k => [k, Math.max(0, parseInt($('#mm-' + k, sc).value, 10) || 0)])); out._fill = !!P.apps && $('#mx-fill', sc).checked;
          return true; } }], onOpen: wireFields });
      if (ok) { PK.forEach(k => { P[k].share = out[k]; if (out._max[k]) P[k].max_per_day = out._max[k]; else delete P[k].max_per_day; }); if (P.apps) P.apps.fill = out._fill; saveConf('content mix ' + PK.map(k => k + ' ' + out[k]).join(' ')); } }
    if (a === 'pillar') { const k = await choiceDialog('What each kind of post covers', PK.map(x => [x, pName(x)]), PK[0]); if (!k) return;
      const q = P[k]; let out = null;
      const ok = await dialog({ title: pName(k), wide: true, body: mfHTML('pl-label', 'Tag on the image', q.label || '', { max: 20 })
        + (k === 'alerts' ? mfHTML('pl-breach', 'Tag for a data breach or security flaw', q.label_breach || '', { max: 20 }) : '')
        + (k === 'ai' ? mfHTML('pl-app', 'Tag for an open-source AI app', q.label_app || '', { max: 20 }) : '')
        + mfHTML('pl-brief', 'What it covers (the story picker reads this)', q.brief || '', { textarea: true, rows: 5 })
        + mfHTML('pl-ins', 'How to write it (added to the rewrite prompt)', q.instructions || '', { textarea: true, rows: 8 }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { label: $('#pl-label', sc).value.trim(), brief: $('#pl-brief', sc).value.trim(), instructions: $('#pl-ins', sc).value.trim() };
          if (k === 'alerts') out.label_breach = $('#pl-breach', sc).value.trim();
          if (k === 'ai') out.label_app = $('#pl-app', sc).value.trim();
          if (!out.label || !out.brief) { snack('Fill in the tag and what it covers', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { Object.assign(q, out); saveConf('pillar ' + k); } }
    if (a === 'screen') { const v = await textDialog('Story picker prompt', c.screen_prompt || '', { textarea: true, rows: 10, wide: true, intro: 'One AI call per posting time reads the new stories and scores the ones worth posting. What each kind of post covers, the posts already made and the stories are added after this text.' }); if (v != null) { c.screen_prompt = v; saveConf('story picker prompt'); } }
    if (a === 'score') { const v = await textDialog('Story score (minimum)', String(c.min_score || 6), { type: 'number', intro: 'From 1 to 10. Higher: fewer, better posts (a posting time can pass without one). Lower: more posts.', validate: x => /^([1-9]|10)$/.test(x.trim()) ? '' : 'Enter a number from 1 to 10' }); if (v != null) { c.min_score = parseInt(v, 10); saveConf('min score ' + v); } }
    if (a === 'image') { let out = null;
      const ok = await dialog({ title: 'Lead picture', body: '<p class="dtxt">Our own pictures show real screens of the app on a device it runs on (iPhone, Galaxy, MacBook or another laptop). For other stories they show the moment the story is about, such as a scam message, on a phone. The words on it are made-up examples without real names. Gemini looks at each one before it is used, and checks every photo for watermarks, credits and big text. The official icon is the last resort; without any good picture the story is skipped.</p>'
        + `<div class="mrow"><span><span class="lbl">Our own pictures first</span><div class="sub">A photo only if that does not work out. Off: the best photo first.</div></span>${swHTML('lp-own', c.own_pictures !== false)}</div>`
        + `<div class="mrow"><span><span class="lbl">Round mark on new pictures</span><div class="sub">White, at the bottom right. Not on older posts, social images or photos that are only linked.</div></span>${swHTML('lp-mark', c.picture_mark !== false)}</div>`
        + `<div class="mrow"><span><span class="lbl">App icon instead of its name</span><div class="sub">For an open-source app few people know: its icon stands on the phone or laptop on the social image, and the headline leaves its name out.</div></span>${swHTML('lp-icon', c.app_icon !== false)}</div>`
        + mfHTML('lp-w', 'Photos: minimum width (px)', String(c.image_min_width || 1600), { type: 'number' })
        + mfHTML('lp-on', 'How exactly it shows the story (1 to 10)', String(c.image_min_on_topic || 8), { type: 'number' })
        + mfHTML('lp-q', 'How good it looks as a header (1 to 10)', String(c.image_min_quality || 6), { type: 'number' })
        + mfHTML('lp-sc', 'Reuse a themed background after (days)', String(c.art_scene_rest_days ?? 90), { type: 'number', hint: 'Only for pictures with the official icon that have no drawn place behind them: the icon stands on a colour gradient, or on a matching background if the story plainly calls for one, such as stars for an AI model named Astra. 0 means always the gradient.' }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { w: parseInt($('#lp-w', sc).value, 10), on: parseInt($('#lp-on', sc).value, 10), q: parseInt($('#lp-q', sc).value, 10), sc: parseInt($('#lp-sc', sc).value, 10), own: $('#lp-own', sc).checked, mark: $('#lp-mark', sc).checked, icon: $('#lp-icon', sc).checked };
          if (!(out.w >= 600)) { snack('Width: at least 600 px', 4000, null, 'warn'); return false; }
          if (![out.on, out.q].every(n => n >= 1 && n <= 10)) { snack('Use numbers from 1 to 10', 4000, null, 'warn'); return false; }
          if (!(out.sc >= 0)) { snack('Background: enter a number of days, or 0', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { c.image_min_width = out.w; c.image_min_on_topic = out.on; c.image_min_quality = out.q; c.art_scene_rest_days = out.sc; c.own_pictures = out.own; c.picture_mark = out.mark; c.app_icon = out.icon; saveConf('lead picture rules'); } }
    if (a === 'drawn') { let out = null; const has = n => !!(ai.secrets && ai.secrets.has(n));
      const F = [['CLOUDFLARE_ACCOUNT_ID', 'dp-acc', 'Account ID', 'text'], ['CLOUDFLARE_AI_TOKEN', 'dp-key', 'API token', 'password']];
      const ok = await dialog({ title: 'Drawn places', body: '<p class="dtxt">Behind the phones and computers in our pictures is a place that suits the story, out of focus: a kitchen in the evening, a market, a desk at a window. A model on your Cloudflare account draws it three times and the best one is used. The free plan covers about 100 drawings a day. We make at most 60, so it never costs anything. Without a key a pattern takes its place.</p>'
        + '<p class="dtxt">Get the key at <a href="https://dash.cloudflare.com/?to=/:account/ai/workers-ai" target="_blank" rel="noopener">Cloudflare → Workers AI</a>: Use REST API → Create a Workers AI API Token. The account ID is on the same page. Both are saved as GitHub secrets.</p>'
        + F.map(([n, id, label, type]) => mfHTML(id, label + (has(n) ? ' (saved, leave empty to keep)' : ''), '', { type })).join(''),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = F.map(([n, id]) => [n, $('#' + id, sc).value.trim()]).filter(x => x[1]);
          const g = Object.fromEntries(out);
          if (g.CLOUDFLARE_ACCOUNT_ID && !/^[0-9a-f]{32}$/i.test(g.CLOUDFLARE_ACCOUNT_ID)) { snack('The account ID has 32 letters and numbers', 4000, null, 'warn'); return false; }
          if (g.CLOUDFLARE_AI_TOKEN && !/^\S{30,}$/.test(g.CLOUDFLARE_AI_TOKEN)) { snack('Paste the whole API token, without spaces', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok && out.length) { for (const [n, v] of out) if (!(await aiPutSecret(n, v))) return; snack('Saved'); automationView(); } }
    if (a === 'search') { let out = null; const has = ai.secrets && ai.secrets.has('BRAVE_API_KEY');
      const ok = await dialog({ title: 'Picture search', body: '<p class="dtxt">When the article, the other feeds and the official website have no clean picture, Brave Search looks for the same story elsewhere on the web. Make a free account at <a href="https://api-dashboard.search.brave.com/" target="_blank" rel="noopener">api-dashboard.search.brave.com</a> (about 1,000 searches a month free) and paste its key here. It is saved as a GitHub secret, never in the site.</p>'
        + mfHTML('ps-key', has ? 'New key (leave empty to keep the current one)' : 'Brave Search API key', '', { type: 'password' })
        + mfHTML('ps-max', 'Searches a day (maximum)', String(c.search_daily_max || 25), { type: 'number', hint: 'A post uses at most 2. 25 a day stays inside the free credit.' }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { key: $('#ps-key', sc).value.trim(), max: parseInt($('#ps-max', sc).value, 10) };
          if (!(out.max >= 0)) { snack('Enter the number of searches a day', 4000, null, 'warn'); return false; }
          if (out.key && /\s/.test(out.key)) { snack('The key has no spaces', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { if (out.key && !(await aiPutSecret('BRAVE_API_KEY', out.key))) return; c.search_daily_max = out.max; saveConf(out.key ? 'picture search key' : 'picture search limit'); } }
    if (a === 'store') { let out = null; const has = n => !!(ai.secrets && ai.secrets.has(n)), mode = c.blogger_pictures || 'own';
      const F = [['BLOGGER_EMAIL', 'ps-to', 'Blogger posting address', 'text'], ['BLOGGER_BLOG', 'ps-blog', 'Public address of that blog', 'text'], ['GMAIL_USER', 'ps-from', 'Gmail address that sends', 'text'], ['GMAIL_APP_PASSWORD', 'ps-pass', 'Gmail app password', 'password']];
      const ok = await dialog({ title: 'Picture storage', body: '<p class="dtxt">Pictures are emailed to a Blogger blog and linked from there at full size. If that fails, the post uses the media repo copy or the original link. All four details are saved as GitHub secrets.</p>'
        + '<p class="dtxt">Posting address: Blogger → Settings → Email → Post using email, with “Publish email immediately”. App password: <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">myaccount.google.com/apppasswords</a>.</p>'
        + radioHTML('ps-mode', 'own', 'Only pictures we make ourselves', mode === 'own') + radioHTML('ps-mode', 'all', 'Every lead picture, including other sites’ photos', mode === 'all') + radioHTML('ps-mode', 'off', 'Off', mode === 'off')
        + F.map(([n, id, label, type]) => mfHTML(id, label + (has(n) ? ' (saved, leave empty to keep)' : ''), '', { type })).join(''),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { mode: $('[name="ps-mode"]:checked', sc).value, v: F.map(([n, id]) => [n, $('#' + id, sc).value.trim()]).filter(x => x[1]) };
          const g = Object.fromEntries(out.v), mail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
          if (g.BLOGGER_EMAIL && !/^[^\s@]+@blogger\.com$/i.test(g.BLOGGER_EMAIL)) { snack('The posting address ends in @blogger.com', 4000, null, 'warn'); return false; }
          if (g.BLOGGER_BLOG && !/^(https?:\/\/)?[\w-]+(\.[\w-]+)+\/?$/i.test(g.BLOGGER_BLOG)) { snack('Enter the blog address, such as https://name.blogspot.com', 4000, null, 'warn'); return false; }
          if (g.GMAIL_USER && !mail.test(g.GMAIL_USER)) { snack('Enter the full Gmail address', 4000, null, 'warn'); return false; }
          if (g.GMAIL_APP_PASSWORD && g.GMAIL_APP_PASSWORD.replace(/\s/g, '').length !== 16) { snack('An app password has 16 letters', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { for (const [n, v] of out.v) if (!(await aiPutSecret(n, v))) return;
        if (out.mode !== mode) { c.blogger_pictures = out.mode; saveConf('picture storage'); } else if (out.v.length) { snack('Saved'); automationView(); } } }
    if (a === 'tools') { let out = null;
      const ok = await dialog({ title: 'Open-source apps', wide: true, body: '<p class="dtxt">Every app is checked before it is written about: an open-source licence, updated in the last 90 days, a new version in the last year, something to install for our readers, and no sign of bought stars. An app that is in no official store also needs two finished versions and real downloads.</p>'
        + `<div class="mrow"><span class="lbl">Look for apps on GitHub</span>${swHTML('tl-on', !!G.on)}</div>`
        + `<div class="mfpair even">${mfHTML('tl-min', 'Stars, at least', String(G.min_stars), { type: 'number' })}${mfHTML('tl-stars', 'Stars, at most', String(c.max_stars || 10000), { type: 'number' })}</div>`
        + mfHTML('tl-age', 'Days an app must exist if no official store has it', String(G.min_age_days), { type: 'number' })
        + '<p class="dtxt">It has to run on at least one of these</p>'
        + Object.entries({ android: 'Android', windows: 'Windows', browser: 'Browser (as an add-on)' }).map(([k, t]) => `<label class="radio"><input type="checkbox" class="tl-pf" value="${k}"${G.platforms.includes(k) ? ' checked' : ''}><span>${t}</span></label>`).join('')
        + mfHTML('tl-topics', 'What to search for (one per line)', G.topics.join('\n'), { textarea: true, rows: 6, ph: 'topic:android-app', hint: 'As in GitHub’s own search: topic:android-app or language:Kotlin. Three are searched each time, in turn. Empty: the built-in list.' })
        + mfHTML('tl-allow', 'Allowed bigger apps (owner/repo, one per line)', (c.tool_allowlist || []).join('\n'), { textarea: true, rows: 4, ph: 'TeamNewPipe/NewPipe' }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          const list = id => $(id, sc).value.split(/\n/).map(x => x.trim()).filter(Boolean);
          out = { on: $('#tl-on', sc).checked, min: parseInt($('#tl-min', sc).value, 10), stars: parseInt($('#tl-stars', sc).value, 10), age: parseInt($('#tl-age', sc).value, 10), pf: $$('.tl-pf:checked', sc).map(i => i.value),
            topics: list('#tl-topics'), allow: list('#tl-allow').map(x => x.replace(/^https?:\/\/github\.com\//i, '').replace(/\/+$/, '')) };
          if (!(out.min >= 0 && out.stars > out.min)) { snack('Stars: the second number must be higher than the first', 4000, null, 'warn'); return false; }
          if (!(out.age >= 0)) { snack('Enter a number of days, or 0', 4000, null, 'warn'); return false; }
          if (!out.pf.length) { snack('Tick at least one: Android, Windows or Browser', 4000, null, 'warn'); return false; }
          const odd = out.topics.find(x => !/^(topic|language):[\w+#.-]+$/i.test(x)); if (odd) { snack('Start with topic: or language: ' + odd, 4000, null, 'warn'); return false; }
          const bad = out.allow.find(x => !/^[\w.-]+\/[\w.-]+$/.test(x)); if (bad) { snack('Not owner/repo: ' + bad, 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { c.max_stars = out.stars; c.tool_allowlist = out.allow; c.github = Object.assign({}, c.github, { on: out.on, min_stars: out.min, min_age_days: out.age, platforms: out.pf });
        if (out.topics.length) c.github.topics = out.topics; else delete c.github.topics;
        saveConf('open-source apps'); } }
    if (a === 'never') { const v = await textDialog('Never post', (c.never_patterns || []).join('\n'), { textarea: true, rows: 12, wide: true, mono: true, intro: 'A story whose headline matches any of these is never posted. For apps, AI tools and other tools, the finished article\'s own headline is checked too. One pattern per line, case does not matter; \\b marks a word edge.',
      validate: x => { for (const l of x.split('\n').map(y => y.trim()).filter(Boolean)) { try { new RegExp(l); } catch (err) { return 'Not a valid pattern: ' + l; } } return ''; } });
      if (v != null) { c.never_patterns = v.split('\n').map(y => y.trim()).filter(Boolean); saveConf('never-post list'); } }
    if (a === 'prompt') { const k = 'prompt' in c ? 'prompt' : 'rewrite_prompt'; const v = await textDialog('Rewrite prompt', c[k] || '', { textarea: true, rows: 10, wide: true }); if (v != null) { c[k] = v; saveConf('rewrite prompt'); } }
    if (a === 'config') { const v = await textDialog('automation/config.json', JSON.stringify(c, null, 2), { textarea: true, rows: 16, mono: true, wide: true, intro: 'The AI keys are GitHub secrets, never stored here.', validate: x => { try { JSON.parse(x); return ''; } catch (err) { return 'Invalid JSON: ' + err.message; } } });
      if (v != null) { try { await commit([{ path: 'automation/config.json', text: v.replace(/\s*$/, '\n') }], 'Automation: settings'); snack('Saved'); automationView(); } catch (err) { snack('Could not save: ' + err.message); } } }
    if (a === 'run') { try { await dispatch('automation.yml'); snack(P ? 'Started: one post in a few minutes, if a story is good enough' : 'Automation started', 5000); } catch (err) { snack(err.message, 8000, null, 'error'); } }
  });
  c.feeds.forEach((f, i) => { $('#feed-' + i).onchange = e => { f.enabled = e.target.checked; saveConf((f.enabled ? 'enable' : 'disable') + ' feed ' + f.name); }; });
  $$('[data-fdel]').forEach(b => b.onclick = async e => { e.stopPropagation(); if (await confirmBox('Remove this feed?', 'Remove')) { c.feeds.splice(+b.dataset.fdel, 1); saveConf('remove feed'); } });
  /* one dialog for adding and editing a feed: name, address, labels, republishing */
  const feedDialog = async f => {
    let v = null;
    const ok = await dialog({ title: f ? 'Edit feed' : 'Add feed',
      body: mfHTML('fn', 'Name', f ? f.name : '') + mfHTML('fu', 'Feed URL', f ? f.url : '', { type: 'url', ph: 'https://example.com/feed' })
        + mfHTML('fl', 'Labels (separate by commas)', f ? (f.labels || []).join(', ') : '', { hint: 'Added to every post from this feed, along with the default labels.' })
        + `<div class="mrow"><span class="lbl">Source allows republishing</span>${swHTML('fr', f ? !!f.reuse_allowed : false)}</div>`
        + (P ? `<p class="dtxt">Kinds of post this feed is used for (none ticked: all of them)</p>` + PK.map(k => `<label class="radio"><input type="checkbox" class="fpil" value="${esc(k)}"${f && (f.pillars || []).includes(k) ? ' checked' : ''}><span>${esc(pName(k))}</span></label>`).join('') : ''),
      actions: [{ label: 'Cancel', value: false }, { label: f ? 'Save' : 'Add', value: true, acc: true, check: sc => {
        v = { name: $('#fn', sc).value.trim(), url: $('#fu', sc).value.trim(), labels: $('#fl', sc).value.split(',').map(s => s.trim()).filter(Boolean), reuse: $('#fr', sc).checked, pillars: $$('.fpil:checked', sc).map(i => i.value) };
        if (!/^https?:\/\//.test(v.url)) { snack('Enter a feed URL'); return false; }
        if (c.feeds.some(x => x !== f && x.url === v.url)) { snack('That feed is already in the list'); return false; }
        return true; } }], onOpen: wireFields });
    return ok ? v : null;
  };
  const noReuseNote = () => snack('This source does not allow republishing: posts will be short summaries with commentary and a link.', 6000);
  $('#fadd').onclick = async () => {
    const v = await feedDialog(null); if (!v) return;
    c.feeds.push(Object.assign({ name: v.name || new URL(v.url).hostname, url: v.url, enabled: true, reuse_allowed: v.reuse, labels: v.labels }, P ? { pillars: v.pillars } : {}));
    if (!v.reuse) noReuseNote();
    saveConf('add feed ' + v.url);
  };
  $$('[data-fedit]').forEach(b => b.onclick = async e => { if (e.target.closest('.sw, [data-fdel]')) return;
    const f = c.feeds[+b.dataset.fedit];
    const v = await feedDialog(f); if (!v) return;
    if (f.reuse_allowed && !v.reuse) noReuseNote();
    Object.assign(f, { name: v.name || new URL(v.url).hostname, url: v.url, reuse_allowed: v.reuse, labels: v.labels }, P ? { pillars: v.pillars } : {});
    saveConf('edit feed ' + f.name);
  });
  $$('[data-q]').forEach(b => b.onclick = () => postAction(b.dataset.q, [b.dataset.f], 'post').then(() => automationView()));
  const qsel = () => $$('.qsel:checked').map(x => x.dataset.f);
  if ($('#qAll')) {
    $('#qAll').onclick = () => { const all = $$('.qsel'); const on = all.some(x => !x.checked); all.forEach(x => { x.checked = on; }); $('#qAll').textContent = on ? 'Select none' : 'Select all'; };
    $('#qApprove').onclick = () => { const f = qsel(); if (!f.length) return snack('Select posts first'); postAction('publish', f, 'post').then(() => automationView()); };
    $('#qReject').onclick = () => { const f = qsel(); if (!f.length) return snack('Select posts first'); postAction('purge', f, 'post').then(() => automationView()); };
  }
  $('#rgo').onclick = async () => {
    const v = id => $(id).value.trim();
    try {
      await dispatch('release.yml', { action: v('#raction'), from: v('#rfrom') ? istISO(fromLocalInput(v('#rfrom'))) : '', to: v('#rto') ? istISO(fromLocalInput(v('#rto'))) : '', label: v('#rlabel'), list: v('#rlist'), limit: v('#rlimit') || '0', dry_run: String($('#rdry').checked) });
      snack('Started. Results appear in the Actions run summary.', 6000);
    } catch (e) { snack('Could not start: ' + e.message); }
  };
}
