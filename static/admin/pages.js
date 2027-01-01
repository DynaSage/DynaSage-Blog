/* Stats, Comments, Earnings, Theme, Reading List, Automation. */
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

/* ====================================================================== Automation (the one addition to Blogger) */
/* Lists that are open stay open when the view is drawn again after a save. jump: the apps menu asked for "Change many posts at once" */
const autoFold = { jump: false };
let autoTurn = 0; /* counts the drawings: one that is no longer wanted (a newer change, another view) is dropped */
const autoRow = (attr, k, v, link) => `<div class="sr" ${attr}><div class="txt"><div class="k${link ? ' lnk' : ''}">${esc(k)}</div>${v ? `<div class="v">${esc(v)}</div>` : ''}</div></div>`;
/* a row that opens the list under it. tone: ok, warn or bad */
const foldRow = (id, k, v, inner, tone) => `<div class="sr opens" data-fold="${id}" role="button" tabindex="0" aria-expanded="${!!autoFold[id]}"><div class="txt"><div class="k">${esc(k)}</div><div class="v${tone ? ' ' + tone : ''}">${esc(v)}</div></div>${ic('expand_more', 'chev')}</div>
      <div class="srsub"${autoFold[id] ? '' : ' hidden'}>${inner}</div>`;
/* the start of a long text, whole words only */
const firstWords = (s, n) => (s.length > n ? s.slice(0, n).replace(/\s+\S*$/, '').replace(/[\s.,:;]+$/, '') + '…' : s);
const isMap = x => !!x && typeof x === 'object' && !Array.isArray(x), same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
/* What is saved: the settings as they are on GitHub (now) with only what was changed here (was: as loaded, mine: as they
   are here), so a page that was open for hours does not bring old settings back. Lists are joined item by item, feeds by address. */
function mergeConf(was, mine, now) {
  if (same(was, mine)) return now;
  if (same(was, now)) return mine;
  if (isMap(mine) && isMap(now)) {
    const old = isMap(was) ? was : {}, out = {};
    for (const k of new Set([...Object.keys(now), ...Object.keys(mine)])) {
      const v = !(k in mine) ? (k in old ? undefined : now[k]) : !(k in now) ? (k in old && same(old[k], mine[k]) ? undefined : mine[k]) : mergeConf(old[k], mine[k], now[k]);
      if (v !== undefined) out[k] = v;
    }
    return out;
  }
  if (!Array.isArray(mine) || !Array.isArray(now)) return mine;
  const list = Array.isArray(was) ? was : [], id = x => (isMap(x) ? x.url : x), had = new Map(list.map(x => [id(x), x])), have = new Set(mine.map(id));
  /* a feed whose address was changed here is still the same feed */
  const ids = mine.map((x, i) => (isMap(x) && mine.length === list.length && !had.has(x.url) && !have.has(list[i].url) ? list[i].url : id(x)));
  const at = new Map(ids.map((k, i) => [k, mine[i]])), there = new Set(now.map(id));
  return now.filter(x => !had.has(id(x)) || at.has(id(x))).map(x => (at.has(id(x)) ? mergeConf(had.get(id(x)), at.get(id(x)), x) : x))
    .concat(mine.filter((x, i) => !there.has(ids[i]) && !(had.has(ids[i]) && same(had.get(ids[i]), x))));
}
/* The Picture storage row: what goes to Blogger, and how the last test went (automation/blogger.py) */
function bloggerLine(c, ai) {
  const mode = c.blogger_pictures || 'own', t = ai.test && ai.test.blogger;
  if (mode === 'off') return 'Blogger is off: our own pictures are kept in the media repo, others are linked from where they live';
  const what = mode === 'all' ? 'Every lead picture goes to Blogger' : 'Our own pictures go to Blogger, others are linked from where they live';
  if (ai.secrets && !['BLOGGER_EMAIL', 'BLOGGER_BLOG', 'GMAIL_USER', 'GMAIL_APP_PASSWORD'].every(n => ai.secrets.has(n))) return 'Blogger is not set up yet: our own pictures are kept in the media repo';
  return what + (t ? (t.ok ? ' · last test worked' : ' · last test failed: ' + t.message) : ' · not tested yet (press Test providers under AI providers)');
}
/* Activity → Blog posts: how it goes today, what is wrong first. lost: runs that stopped before they could write their record */
function autoHealth(c, log, state, lost) {
  const now = istISO(new Date()), today = now.slice(0, 10), min = t => { const [h, m] = t.split(':'); return h * 60 + +m; }, at = min(now.slice(11, 16));
  const last = log[0] || {}, mb = last.deployed_mb != null ? last.deployed_mb : last.size_mb;
  if (last.result === 'halted') return { k: 'bad', t: 'Paused: the site is near its storage limit' + (mb != null ? ` (${Math.round(mb)} MB)` : '') };
  const n = Object.values(state.processed || {}).filter(v => v.file && v.day === today).length, cap = +c.daily_cap || 0, gone = (state.slots || {})[today] || [];
  const times = (c.post_times || []).map(t => t.padStart(5, '0')).sort(), due = times.filter(t => min(t) <= at && at - min(t) <= 150).pop(), next = times.find(t => min(t) > at);
  const bits = [times.length ? `${n} of ${Math.max(n, Math.min(cap, times.length))} posted today` : `${n} posted today`];
  if (!c.enabled) return { k: '', t: ['Switched off', ...bits].join(' · ') };
  if (times.length) bits.push(n < cap && due && !gone.includes(due) ? 'the next one is due now' : n < cap && next ? 'next one at ' + next : 'next one tomorrow at ' + times[0]);
  if (!log.length) return { k: '', t: ['No runs yet', ...bits.slice(1)].join(' · ') };
  const post = log.find(r => r.created > 0), hours = post ? (Date.now() - new Date(post.started)) / 36e5 : null, fails = log.slice(0, 5).filter(r => r.result === 'failed' || r.result === 'stalled').length;
  const wrong = [lost && 'A run stopped with an error', fails && `${fails} of the last 5 runs had a problem`, hours > 26 && (hours > 47 ? `No post for ${Math.round(hours / 24)} days` : 'No post since yesterday')].filter(Boolean);
  return { k: fails >= 3 || hours > 48 || (!post && log.length >= 3) ? 'bad' : wrong.length ? 'warn' : 'ok', t: wrong.concat(bits).join(' · ') };
}
/* ... and its list: what each run did, in words (an entry of automation/runs.json) */
function runRow(r, idx, state, pName) {
  const big = s => s[0].toUpperCase() + s.slice(1), notes = String(r.note || '').split('; ').filter(Boolean), look = /^looked for stories only: (\d+) new, (\d+)/.exec(notes[0] || '');
  const none = look ? `Quiet check: ${look[1]} new stories, ${look[2]} good enough to keep` : 'Nothing posted' + (r.result === 'disabled' ? ': new posts were switched off' : r.result === 'halted' ? ': the site is near its storage limit'
    : r.result === 'stalled' ? ': no AI provider was available' : /^nothing good enough/.test(notes[0] || '') ? ': no story was good enough' : /^daily cap/.test(notes[0] || '') ? ': that day already had its most posts' : '');
  if (look || /^(nothing good enough|daily cap)/.test(notes[0] || '')) notes.shift();
  const posts = (r.files || []).map(f => { const x = idx.find(i => i.f === f); return x ? `<div><a ${x.s === 'published' ? `href="${esc(SITE + x.u)}" target="_blank" rel="noopener"` : `href="#edit/${encodeURIComponent(f)}"`}>${esc(x.t)}</a></div>`
    : `<div>${esc((Object.values(state.processed || {}).find(v => v.file === f) || {}).title || f.split('/').pop())}</div>`; }).join('');
  const how = Object.keys(r.pillars || {}).map(pName).concat(Object.keys(r.ai || {}).map(k => (AI[k] || [k])[0])).join(' · ');
  const bad = (r.errors || []).slice(0, 3).map(big), more = notes.map(big).concat((r.skipped_feeds || []).map(x => 'Feed not read: ' + x));
  return `<tr><td data-label="When"><div>${esc(dayTime(r.started))}${r.slot ? '' : '<div class="meta">started by hand</div>'}</div></td><td data-label="Post"><div>${posts || esc(none)}${how ? `<div class="meta">${esc(how)}</div>` : ''}</div></td>
      <td data-label="Notes"${bad.length || more.length ? '' : ' class="empty"'}><div>${bad.map(x => `<div class="meta ${r.created ? 'warn' : 'bad'}">${esc(x)}</div>`).join('')}${more.map(x => `<div class="meta">${esc(x)}</div>`).join('')}</div></td></tr>`;
}
/* Activity → Up next: the stories waiting (automation/state.json "screen": address → [kind, score, day, subject, story]), in the order
   run.py would take them if nothing better came in: the kind of post furthest behind its share (pillar_order), then its best story (rank) */
const GIT = 'https://github.com/search'; /* stands for "Apps from GitHub" where a feed's address is kept (automation/finds.py) */
function upNext(c, state) {
  const day = n => istISO(new Date(Date.now() - n * 864e5)).slice(0, 10), done = state.processed || {}, on = Object.entries(c.pillars || {}).filter(x => +x[1].share > 0);
  const from = new Map((c.feeds || []).filter(f => f.enabled).map(f => [f.url, f.name])), skip = new Set(c.skip_stories || []); if ((c.github || {}).on !== false) from.set(GIT, 'GitHub');
  const never = (c.never_patterns || []).flatMap(p => { try { return [new RegExp(p, 'i')]; } catch (e) { return []; } }), age = s => (s.feed === GIT ? 60 : +c.max_age_days || 7);
  const left = Object.entries(state.screen || {}).reverse().filter(([k, [, score, found, , s]]) => s && from.has(s.feed) && !done[k] && !skip.has(k) && score >= (+c.min_score || 6) && found >= day(age(s))
    && !(s.published && Date.parse(s.published) < Date.now() - age(s) * 864e5) && ![s.title, ...(s.categories || [])].some(t => never.some(r => r.test(t))))
    .map(([k, [kind, score, found, , s]]) => ({ k, kind, score, found, title: s.title, from: from.get(s.feed), git: s.feed === GIT, sort: s.kind, rank: score + (s.stores ? .5 : 0) }));
  const made = Object.values(done).filter(v => v.file && v.pillar), hist = made.map(v => v.pillar), rested = new Set(Object.values(done).filter(v => v.kind && v.day >= day(14)).map(v => v.kind));
  const sum = on.reduce((n, x) => n + +x[1].share, 0), most = Math.max(1, Math.min(+c.daily_cap || 5, (c.post_times || []).length || 99)), out = [];
  let n = Object.values(done).filter(v => v.file && v.day === day(0)).length, had = made.filter(v => v.day === day(0)).map(v => v.pillar);
  while (left.length) {
    const h = hist.slice(-20), first = [], last = [], times = (a, k) => a.filter(x => x === k).length;
    for (const [k, v] of on) if (v.max_per_day != null && times(had, k) >= +v.max_per_day) { if (v.fill) last.push(k); } else first.push([v.share / sum * (h.length + 1) - times(h, k), k]);
    const kind = n < most && first.sort((a, b) => b[0] - a[0] || (a[1] < b[1] ? 1 : -1)).map(x => x[1]).concat(last).find(k => left.some(s => s.kind === k));
    if (!kind) { if (!n) break; n = 0; had = []; continue; } /* the next day */
    const worth = s => s.rank - (s.sort && rested.has(s.sort) ? 2 : 0), best = left.filter(s => s.kind === kind).reduce((a, b) => (worth(b) > worth(a) ? b : a));
    left.splice(left.indexOf(best), 1); out.push(best); hist.push(kind); had.push(kind); n++; if (best.sort) rested.add(best.sort);
  }
  return out;
}
const NEXT_SHOWN = 12;
function nextRows(list, pName) {
  const found = d => { const t = dayTime(d + 'T12:00:00+05:30').split(', ')[0]; return 'found ' + (/day$/.test(t) ? t.toLowerCase() : 'on ' + t); };
  const row = s => `<div class="sr" data-story="${esc(s.k)}"><div class="txt"><div class="k">${esc(firstWords(s.title, 110))}</div><div class="v">${esc([pName(s.kind), `score ${s.score} of 10`, s.from, found(s.found)].join(' · '))}</div></div><button class="ib" data-skip title="Skip this story" aria-label="Skip this story">${ic('close')}</button></div>`;
  const rest = list.length - NEXT_SHOWN;
  return !list.length ? '<div class="srbox"><p class="dtxt">New stories are looked for at every posting time.</p></div>'
    : `<div class="srbox"><p class="dtxt">The order can change: better stories may come in, and each one is checked again before it is written. A story you skip is never posted.</p></div>${list.slice(0, NEXT_SHOWN).map(row).join('')}`
      + (rest > 0 ? (autoFold.allnext ? '' : autoRow('data-allnext', `Show ${rest} more`, '', true)) + `<div${autoFold.allnext ? '' : ' hidden'}>${list.slice(NEXT_SHOWN).map(row).join('')}</div>` : '');
}
async function automationView() {
  const again = !!$('#autoPage') && view.name === 'automation', turn = ++autoTurn;
  if (!again) loading(); /* drawn again after a save: the page stays as it is until the new one is ready */
  const [conf, runsF, ai, runs, idx, soc] = await Promise.all([getFile('automation/config.json'), getFile('automation/runs.json'), aiLoad(),
    gh(`${R()}/actions/workflows/automation.yml/runs?status=failure&per_page=5`).catch(() => ({ workflow_runs: [] })), loadIndex(), getFile('automation/social.json').then(f => (f ? JSON.parse(f.text) : {})).catch(() => ({}))]);
  if (turn !== autoTurn || view.name !== 'automation') return;
  const c = conf ? JSON.parse(conf.text) : { feeds: [] }, state = ai.state;
  /* the kinds of post (config "pillars"): apps, ai, tools, alerts */
  const P = c.pillars && Object.keys(c.pillars).length ? c.pillars : null, PK = P ? Object.keys(P) : [];
  const pName = k => ({ apps: 'Open-source apps', ai: 'AI tools', tools: 'Tips and other tools', alerts: 'Security alerts' })[k] || k;
  /* apps straight from GitHub (config "github", automation/finds.py) */
  const G = Object.assign({ on: true, min_stars: 200, min_age_days: 60, platforms: ['android', 'windows', 'browser'], topics: [] }, c.github || {}), GP = { android: 'Android', windows: 'Windows', browser: 'browsers' };
  const log = runsF ? JSON.parse(runsF.text) : [], num = n => Number(n).toLocaleString('en-US'), start = t => firstWords(String(t || ''), 90);
  const queue = idx.filter(x => x.a && x.s === 'draft'), waiting = P ? upNext(c, state) : [];
  /* failed on GitHub within a day, but not in our own record: stopped halfway */
  const lost = (runs.workflow_runs || []).filter(w => Date.now() - Date.parse(w.created_at) < 864e5 && !log.some(r => Date.parse(r.started) >= Date.parse(w.created_at) && Date.parse(r.started) <= Date.parse(w.updated_at)));
  const health = autoHealth(c, log, state, lost.length), first = waiting[0], on = c.feeds.filter(f => f.enabled).length, times = [...(c.post_times || [])].sort(), feedsOn = `${on} feed${on === 1 ? '' : 's'}`;
  const row = (a, k, v) => autoRow(`data-a="${a}"`, k, v), promptRow = row('prompt', 'Prompt for writing', start(c.prompt || c.rewrite_prompt));
  const actions = `https://github.com/${cfg.owner}/${cfg.repo}/actions/workflows/automation.yml`, blogger = ai.test && ai.test.blogger, noStore = (c.blogger_pictures || 'own') !== 'off' && blogger && !blogger.ok;
  const y = scrollY, focus = again && document.activeElement ? document.activeElement.id : '';
  shell(`<div class="pg" id="autoPage">
    <h1>Automation</h1>
    <div class="set in"><section class="scard" id="activity"><h3>Activity</h3>
      ${foldRow('runs', 'Blog posts', health.t, `<div class="srbox"><table class="list runs"><tr><th>When</th><th>Post</th><th>Notes</th></tr>
      ${log.slice(0, 15).map(r => runRow(r, idx, state, pName)).join('') || '<tr><td colspan="3" style="color:var(--muted)">No runs yet</td></tr>'}</table>
      <p class="dtxt">${lost.length ? `Stopped with an error: ${lost.map(w => `<a href="${esc(w.html_url)}" target="_blank" rel="noopener">${esc(dayTime(w.created_at))}</a>`).join(' · ')}<br>` : ''}<a href="${actions}" target="_blank" rel="noopener">Every run on GitHub</a></p></div>`, health.k)}
      ${P ? foldRow('next', 'Up next', first ? `${first.git ? first.title.split(': ')[0] : first.title}${waiting.length > 1 ? ` · ${waiting.length - 1} more waiting` : ''}` : 'No story is waiting', nextRows(waiting, pName)) : ''}
      ${socialHistory(soc)}
    </section></div>
    ${queue.length || c.mode !== 'publish' ? `<div class="pghead sub"><h3>Review queue <span>(${queue.length})</span></h3>
      ${queue.length ? `<button class="mbtn" id="qAll">Select all</button><button class="mbtn" id="qApprove">Approve selected</button><button class="mbtn" id="qReject" style="color:var(--danger)">Reject selected</button>` : ''}</div>
    ${queue.slice(0, 100).map(x => `<div class="crow" style="align-items:center"><label class="radio pick"><input type="checkbox" class="qsel" data-f="${esc(x.f)}"></label><div class="cb2"><div class="who"><a href="#edit/${encodeURIComponent(x.f)}">${esc(x.t)}</a></div><div class="meta">${esc(shortDate(x.d))} · ${esc((x.l || []).join(', '))}</div></div>
      <div class="cacts"><button class="ib" data-q="publish" data-f="${esc(x.f)}" title="Approve and publish">${ic('send')}</button><button class="ib" data-q="purge" data-f="${esc(x.f)}" title="Reject">${ic('delete_forever')}</button></div></div>`).join('') || '<p style="color:var(--muted)">Nothing waiting for review.</p>'}<hr class="sep">` : ''}
    <div class="set in"><section class="scard" id="blogposts"><h3>Blog posts</h3>
      <div class="sr" data-a="enabled"><div class="txt"><div class="k">Write new posts</div><div class="v">Reads the sources below on a schedule and writes posts with AI</div></div>${swHTML('a-enabled', !!c.enabled)}</div>
      ${row('mode', 'When a post is ready', c.mode === 'publish' ? 'Publish right away' : 'Save as a draft for review')}
      ${foldRow('times', 'Schedule', `${times.join(' · ') || 'Every 3 hours'} · at most ${c.daily_cap} a day`, row('times', 'Posting times (IST)', times.join(' · ') || 'Every 3 hours') + row('cap', 'Most posts a day', c.daily_cap)
        + (P ? row('looks', 'Quiet check (IST)', (c.look_times || []).length ? c.look_times.join(' · ') + ': reads and scores new stories, posts nothing' : 'Off') : ''))}
      ${foldRow('sources', 'Sources', P && G.on ? `GitHub and ${feedsOn}` : feedsOn, (P ? row('tools', 'Apps from GitHub', (G.on ? `${num(G.min_stars)} to ${num(c.max_stars || 10000)} stars, for ${G.platforms.map(p => GP[p] || p).join(', ').replace(/, ([^,]*)$/, ' and $1')}` : `Off: only apps the feeds write about, up to ${num(c.max_stars || 10000)} stars`)
        + ((c.tool_allowlist || []).length ? `, plus ${c.tool_allowlist.length} allowed bigger one${c.tool_allowlist.length > 1 ? 's' : ''}` : '') + '. Each is checked first and never posted twice') : '')
        + foldRow('feeds', 'Feeds', `${on} on · ${c.feeds.length - on} off`, c.feeds.map((f, i) => [f, i]).sort((a, b) => !!b[0].enabled - !!a[0].enabled || a[1] - b[1]).map(([f, i]) => `<div class="sr" data-fedit="${i}"><div class="txt"><div class="k">${esc(f.name)}</div><div class="v url" title="${esc(f.url)}">${esc(f.url.replace(/^https?:\/\/(www\.)?/, ''))}</div><div class="v">${esc([P ? ((f.pillars || []).length ? 'For ' + f.pillars.map(pName).join(', ') : 'For every kind of post') : '', (f.labels || []).length ? 'Labels: ' + f.labels.join(', ') : '', f.reuse_allowed ? '' : 'Short summaries with a link only'].filter(Boolean).join(' · '))}</div></div>${swHTML('feed-' + i, !!f.enabled)}</div>`).join('')
          + autoRow('id="fadd"', 'Add feed', '', true)))}
      ${foldRow('topics', 'Topics and writing', P ? 'Content mix, kinds of post, prompts, story score and the never-post list' : 'Prompt and the never-post list', (P ? row('mix', 'Content mix', PK.map(k => `${pName(k)} ${P[k].share || 0}%${P[k].max_per_day ? `, at most ${P[k].max_per_day} a day` : ''}`).join(' · '))
        + row('pillar', 'Kinds of post', PK.map(k => `${pName(k)} (${P[k].label || k})`).join(' · ') + ': topics, image tag and how each is written')
        + row('score', 'Lowest story score', `${c.min_score || 6} of 10: how likely people are to save or share it. Stories below are not used`)
        + row('screen', 'Prompt for choosing stories', start(c.screen_prompt)) : '') + promptRow
        + row('never', 'Never post', `${(c.never_patterns || []).length} patterns: abuse tools, piracy, downloaders, crypto…`))}
      ${P ? foldRow('pictures', 'Pictures', noStore ? 'Picture storage: the last test failed' : 'Lead picture, picture search and picture storage', row('image', 'Lead picture', (c.own_pictures !== false ? 'Our own first: real screens of the app on a phone or laptop it runs on, or the moment the story is about, on a phone. A photo only if that does not work out' : `A photo of at least ${c.image_min_width || 1600} px, no watermark, checked by Gemini. Our own picture if none is good enough`) + ' · ' + (c.picture_mark !== false ? 'with our round mark' : 'without our round mark'))
        + row('search', 'Picture search', ai.secrets && ai.secrets.has('BRAVE_API_KEY') ? `Brave Search key added · at most ${c.search_daily_max || 25} searches a day` : 'No Brave Search key: only the feeds and official websites are searched')
        + row('store', 'Picture storage', bloggerLine(c, ai)), noStore ? 'warn' : '') : ''}
      ${aiCard(c, ai)}
      ${autoRow('data-a="run"', P ? 'Post one now' : 'Run now', P ? 'Picks the best story waiting and posts it now, whatever the posting times' : '', true)}
    </section>
    ${socialCard(c, ai, soc)}
    <section class="scard" id="release"><h3>Advanced</h3>
      ${foldRow('release', 'Change many posts at once', 'Publish them, hide them or keep them out of Google', `<div class="srbox">
      <p class="dtxt">Hidden posts stay here in the admin and can be published again any time.</p>
      ${ctlHTML('raction', 'What to do', '<select id="raction"><option value="published">Publish</option><option value="noindex">Publish, but keep out of Google</option><option value="hidden">Hide</option></select>')}
      ${ctlHTML('rfrom', 'Posts dated from (optional)', '<input type="datetime-local" id="rfrom">')}
      ${ctlHTML('rto', 'Posts dated until (optional)', '<input type="datetime-local" id="rto">')}
      ${mfHTML('rlabel', 'Only posts with this label (optional)', '')}${mfHTML('rlist', 'Only addresses listed in a repository file (optional)', '', { ph: 'automation/release-list.txt' })}
      ${mfHTML('rlimit', 'At most this many posts (0 = all)', '0', { type: 'number', hint: 'The newest ones first.' })}
      <div class="mrow"><span class="lbl">Only show what would change</span>${swHTML('rdry', true)}</div>
      <button class="fbtn" id="rgo">${ic('rocket_launch')}Start</button></div>`)}
      ${row('config', 'Settings file', 'automation/config.json')}
    </section></div>
    </div>`, { still: again });
  if (again) { scrollTo(0, y); const f = focus && document.getElementById(focus); if (f) f.focus({ preventScroll: true }); }
  wireFields($('#main'));
  /* was: the settings as this page knows them, with what the cards filled in just now. One save after the other */
  let was = JSON.parse(JSON.stringify(c)), saves = 0, line = Promise.resolve();
  const saveConf = (msg, o = {}) => { autoTurn++; saves++; return (line = line.then(async () => {
    const mine = JSON.parse(JSON.stringify(c)); let ok = true;
    try {
      await commit(async sha => { const f = await getFile('automation/config.json', sha); return [{ path: 'automation/config.json', text: JSON.stringify(mergeConf(was, mine, f ? JSON.parse(f.text) : {}), null, 2) + '\n' }]; }, 'Automation: ' + msg);
      was = mine; snack(o.said || 'Saved', o.undo ? 8000 : 4000, o.undo ? { label: 'Undo', fn: o.undo } : null, 'done');
    } catch (e) { ok = false; snack('Could not save: ' + e.message); }
    if (!--saves && ok && view.name === 'automation') automationView();
    return ok;
  })); };
  aiWire(c, ai, saveConf);
  socialWire(c, ai, soc, saveConf);
  $$('[data-fold]').forEach(h => aiFold(h, h.nextElementSibling, o => { autoFold[h.dataset.fold] = o; }));
  if (autoFold.jump) { autoFold.jump = false; $('#release').scrollIntoView({ block: 'start' }); }
  $$('[data-story]').forEach(r => r.onclick = e => { const k = r.dataset.story; if (!e.target.closest('[data-skip]')) return window.open(k, '_blank', 'noopener');
    c.skip_stories = (c.skip_stories || []).filter(x => x !== k).concat(k).slice(-200); slide(r, false);
    saveConf('skip a story', { said: 'Skipped', undo: () => { c.skip_stories = c.skip_stories.filter(x => x !== k); saveConf('put a story back'); } }); });
  if ($('[data-allnext]')) $('[data-allnext]').onclick = e => { const r = e.currentTarget; autoFold.allnext = true; slide(r.nextElementSibling, true); r.remove(); };
  $('#a-enabled').onchange = e => { c.enabled = e.target.checked; saveConf(c.enabled ? 'turn on' : 'turn off'); };
  $$('[data-a]').forEach(r => r.onclick = async e => {
    if (e.target.closest('.sw')) return;
    const a = r.dataset.a;
    if (a === 'enabled') { $('#a-enabled').checked = !$('#a-enabled').checked; $('#a-enabled').onchange({ target: $('#a-enabled') }); }
    if (a === 'mode') { const v = await choiceDialog('When a post is ready', [['publish', 'Publish right away'], ['review', 'Save as a draft for review']], c.mode || 'review'); if (v) { c.mode = v; saveConf('mode ' + v); } }
    if (a === 'cap') { const v = await textDialog('Most posts a day', String(c.daily_cap), { type: 'number' }); if (v != null && parseInt(v, 10) >= 0) { c.daily_cap = parseInt(v, 10); saveConf('daily cap ' + v); } }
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
    if (a === 'pillar') { const k = await choiceDialog('Kinds of post', PK.map(x => [x, pName(x)]), PK[0]); if (!k) return;
      const q = P[k]; let out = null;
      const ok = await dialog({ title: pName(k), wide: true, body: mfHTML('pl-label', 'Tag on the image', q.label || '', { max: 20 })
        + (k === 'alerts' ? mfHTML('pl-breach', 'Tag for a data breach or security flaw', q.label_breach || '', { max: 20 }) : '')
        + (k === 'ai' ? mfHTML('pl-app', 'Tag for an open-source AI app', q.label_app || '', { max: 20 }) : '')
        + mfHTML('pl-brief', 'What it covers (read when stories are chosen)', q.brief || '', { textarea: true, rows: 5 })
        + mfHTML('pl-ins', 'How to write it (added to the prompt for writing)', q.instructions || '', { textarea: true, rows: 8 }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { label: $('#pl-label', sc).value.trim(), brief: $('#pl-brief', sc).value.trim(), instructions: $('#pl-ins', sc).value.trim() };
          if (k === 'alerts') out.label_breach = $('#pl-breach', sc).value.trim();
          if (k === 'ai') out.label_app = $('#pl-app', sc).value.trim();
          if (!out.label || !out.brief) { snack('Fill in the tag and what it covers', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { Object.assign(q, out); saveConf('pillar ' + k); } }
    if (a === 'screen') { const v = await textDialog('Prompt for choosing stories', c.screen_prompt || '', { textarea: true, rows: 10, wide: true, intro: 'One AI call per posting time reads the new stories and scores the ones worth posting. What each kind of post covers, the posts already made and the stories are added after this text.' }); if (v != null) { c.screen_prompt = v; saveConf('prompt for choosing stories'); } }
    if (a === 'score') { const v = await textDialog('Lowest story score', String(c.min_score || 6), { type: 'number', intro: 'From 1 to 10. Higher: fewer, better posts (a posting time can pass without one). Lower: more posts.', validate: x => /^([1-9]|10)$/.test(x.trim()) ? '' : 'Enter a number from 1 to 10' }); if (v != null) { c.min_score = parseInt(v, 10); saveConf('min score ' + v); } }
    if (a === 'image') { let out = null;
      const ok = await dialog({ title: 'Lead picture', body: '<p class="dtxt">Our own pictures show real screens of the app on a device it runs on (iPhone, Galaxy, MacBook or another laptop). For other stories they show the moment the story is about, such as a scam message, on a phone. The words on it are made-up examples without real names. Gemini looks at each one before it is used, and checks every photo for watermarks, credits and big text. The official icon is the last resort; without any good picture the story is skipped.</p>'
        + `<div class="mrow"><span><span class="lbl">Our own pictures first</span><div class="sub">A photo only if that does not work out. Off: the best photo first.</div></span>${swHTML('lp-own', c.own_pictures !== false)}</div>`
        + `<div class="mrow"><span><span class="lbl">Round mark on new pictures</span><div class="sub">White, at the bottom right. Not on older posts, social images or photos that are only linked.</div></span>${swHTML('lp-mark', c.picture_mark !== false)}</div>`
        + `<div class="mrow"><span><span class="lbl">App icon instead of its name</span><div class="sub">For an open-source app few people know: its icon stands on the phone or laptop on the social image, and the headline leaves its name out.</div></span>${swHTML('lp-icon', c.app_icon !== false)}</div>`
        + mfHTML('lp-w', 'Photos: minimum width (px)', String(c.image_min_width || 1600), { type: 'number' })
        + mfHTML('lp-on', 'Photos: how exactly they show the story (1 to 10)', String(c.image_min_on_topic || 8), { type: 'number' })
        + mfHTML('lp-q', 'Photos: how good they look (1 to 10)', String(c.image_min_quality || 6), { type: 'number' })
        + mfHTML('lp-sc', 'Reuse a themed background after (days)', String(c.art_scene_rest_days ?? 90), { type: 'number', hint: 'Only for pictures with the official icon that have no drawn place behind them: the icon stands on a colour gradient, or on a matching background if the story plainly calls for one, such as stars for an AI model named Astra. 0 means always the gradient.' }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { w: parseInt($('#lp-w', sc).value, 10), on: parseInt($('#lp-on', sc).value, 10), q: parseInt($('#lp-q', sc).value, 10), sc: parseInt($('#lp-sc', sc).value, 10), own: $('#lp-own', sc).checked, mark: $('#lp-mark', sc).checked, icon: $('#lp-icon', sc).checked };
          if (!(out.w >= 600)) { snack('Width: at least 600 px', 4000, null, 'warn'); return false; }
          if (![out.on, out.q].every(n => n >= 1 && n <= 10)) { snack('Use numbers from 1 to 10', 4000, null, 'warn'); return false; }
          if (!(out.sc >= 0)) { snack('Background: enter a number of days, or 0', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { c.image_min_width = out.w; c.image_min_on_topic = out.on; c.image_min_quality = out.q; c.art_scene_rest_days = out.sc; c.own_pictures = out.own; c.picture_mark = out.mark; c.app_icon = out.icon; saveConf('lead picture rules'); } }
    if (a === 'search') { let out = null; const has = ai.secrets && ai.secrets.has('BRAVE_API_KEY');
      const ok = await dialog({ title: 'Picture search', body: '<p class="dtxt">When the article, the other feeds and the official website have no clean picture, Brave Search looks for the same story elsewhere on the web. Make a free account at <a href="https://api-dashboard.search.brave.com/" target="_blank" rel="noopener">api-dashboard.search.brave.com</a> (about 1,000 searches a month free) and paste its key here. It is saved as a GitHub secret, never in the site.' + (has ? ' Leave the field empty to keep the saved key.' : '') + '</p>'
        + mfHTML('ps-key', has ? 'Brave key (saved)' : 'Brave Search API key', '', { type: 'password' })
        + mfHTML('ps-max', 'Searches a day (maximum)', String(c.search_daily_max || 25), { type: 'number', hint: 'A post uses at most 2. 25 a day stays inside the free credit.' }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => {
          out = { key: $('#ps-key', sc).value.trim(), max: parseInt($('#ps-max', sc).value, 10) };
          if (!(out.max >= 0)) { snack('Enter the number of searches a day', 4000, null, 'warn'); return false; }
          if (out.key && /\s/.test(out.key)) { snack('The key has no spaces', 4000, null, 'warn'); return false; }
          return true; } }], onOpen: wireFields });
      if (ok) { if (out.key && !(await aiPutSecret('BRAVE_API_KEY', out.key))) return; c.search_daily_max = out.max; saveConf(out.key ? 'picture search key' : 'picture search limit'); } }
    if (a === 'store') { let out = null; const has = n => !!(ai.secrets && ai.secrets.has(n)), mode = c.blogger_pictures || 'own';
      const F = [['BLOGGER_EMAIL', 'ps-to', 'Blogger posting address', 'text'], ['BLOGGER_BLOG', 'ps-blog', 'Public address of that blog', 'text'], ['GMAIL_USER', 'ps-from', 'Gmail address that sends', 'text'], ['GMAIL_APP_PASSWORD', 'ps-pass', 'Gmail app password', 'password']];
      const ok = await dialog({ title: 'Picture storage', body: '<p class="dtxt">Pictures are emailed to a Blogger blog and linked from there at full size. If that fails, the post uses the media repo copy or the original link. All four details are saved as GitHub secrets.' + (F.some(x => has(x[0])) ? ' Leave a saved field empty to keep it.' : '') + '</p>'
        + '<p class="dtxt">Posting address: Blogger → Settings → Email → Post using email, with “Publish email immediately”. App password: <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">myaccount.google.com/apppasswords</a>.</p>'
        + radioHTML('ps-mode', 'own', 'Only pictures we make ourselves', mode === 'own') + radioHTML('ps-mode', 'all', 'Every lead picture, including other sites’ photos', mode === 'all') + radioHTML('ps-mode', 'off', 'Off', mode === 'off')
        + F.map(([n, id, label, type]) => mfHTML(id, label + (has(n) ? ' (saved)' : ''), '', { type })).join(''),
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
      const ok = await dialog({ title: 'Apps from GitHub', wide: true, body: '<p class="dtxt">Every app is checked before it is written about: an open-source licence, updated in the last 90 days, a new version in the last year, something to install for our readers, and no sign of bought stars. An app that is in no official store also needs two finished versions and real downloads.</p>'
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
        saveConf('apps from GitHub'); } }
    if (a === 'never') { const v = await textDialog('Never post', (c.never_patterns || []).join('\n'), { textarea: true, rows: 12, wide: true, mono: true, intro: 'A story whose headline matches any of these is never posted. For apps, AI tools and other tools, the finished article\'s own headline is checked too. One pattern per line, case does not matter; \\b marks a word edge.',
      validate: x => { for (const l of x.split('\n').map(y => y.trim()).filter(Boolean)) { try { new RegExp(l); } catch (err) { return 'Not a valid pattern: ' + l; } } return ''; } });
      if (v != null) { c.never_patterns = v.split('\n').map(y => y.trim()).filter(Boolean); saveConf('never-post list'); } }
    if (a === 'prompt') { const k = 'prompt' in c ? 'prompt' : 'rewrite_prompt'; const v = await textDialog('Prompt for writing', c[k] || '', { textarea: true, rows: 10, wide: true }); if (v != null) { c[k] = v; saveConf('prompt for writing'); } }
    if (a === 'config') { const v = await textDialog('Settings file', JSON.stringify(c, null, 2), { textarea: true, rows: 16, mono: true, wide: true, intro: 'This is automation/config.json. The AI keys are GitHub secrets, never stored here.', validate: x => { try { return isMap(JSON.parse(x)) ? '' : 'Invalid JSON: it must start with { and end with }'; } catch (err) { return 'Invalid JSON: ' + err.message; } } });
      if (v != null) { Object.keys(c).forEach(k => { delete c[k]; }); Object.assign(c, JSON.parse(v)); saveConf('settings file'); } }
    if (a === 'run') { try { await dispatch('automation.yml'); snack(P ? 'Started: one post in a few minutes, if a story is good enough' : 'Automation started', 5000); } catch (err) { snack(err.message, 8000, null, 'error'); } }
  });
  c.feeds.forEach((f, i) => { $('#feed-' + i).onchange = e => { f.enabled = e.target.checked; saveConf((f.enabled ? 'enable' : 'disable') + ' feed ' + f.name); }; });
  /* one dialog for adding and editing a feed: name, address, labels, republishing. null: cancelled, 'remove': take it out */
  const feedDialog = async f => {
    let v = null;
    const ok = await dialog({ title: f ? 'Edit feed' : 'Add feed',
      body: mfHTML('fn', 'Name', f ? f.name : '') + mfHTML('fu', 'Feed address', f ? f.url : '', { type: 'url', ph: 'https://example.com/feed' })
        + mfHTML('fl', 'Labels (separate by commas)', f ? (f.labels || []).join(', ') : '', { hint: 'Added to every post from this feed, along with the default labels.' })
        + `<div class="mrow"><span class="lbl">Source allows republishing</span>${swHTML('fr', f ? !!f.reuse_allowed : false)}</div>`
        + (P ? `<p class="dtxt">Kinds of post this feed is used for (none ticked: all of them)</p>` + PK.map(k => `<label class="radio"><input type="checkbox" class="fpil" value="${esc(k)}"${f && (f.pillars || []).includes(k) ? ' checked' : ''}><span>${esc(pName(k))}</span></label>`).join('') : ''),
      actions: [].concat(f ? [{ label: 'Remove', value: 'remove', left: true }] : [], [{ label: 'Cancel', value: false }, { label: f ? 'Save' : 'Add', value: true, acc: true, check: sc => {
        v = { name: $('#fn', sc).value.trim(), url: $('#fu', sc).value.trim(), labels: $('#fl', sc).value.split(',').map(s => s.trim()).filter(Boolean), reuse: $('#fr', sc).checked, pillars: $$('.fpil:checked', sc).map(i => i.value) };
        if (!/^https?:\/\//.test(v.url)) { snack('Enter the address of the feed'); return false; }
        if (c.feeds.some(x => x !== f && x.url === v.url)) { snack('That feed is already in the list'); return false; }
        return true; } }]), onOpen: wireFields });
    return ok === 'remove' ? ok : ok ? v : null;
  };
  const noReuseNote = () => snack('This source does not allow republishing: posts will be short summaries with commentary and a link.', 6000);
  $('#fadd').onclick = async () => {
    const v = await feedDialog(null); if (!v) return;
    c.feeds.push(Object.assign({ name: v.name || new URL(v.url).hostname, url: v.url, enabled: true, reuse_allowed: v.reuse, labels: v.labels }, P ? { pillars: v.pillars } : {}));
    if (!v.reuse) noReuseNote();
    saveConf('add feed ' + v.url);
  };
  $$('[data-fedit]').forEach(b => b.onclick = async e => { if (e.target.closest('.sw')) return;
    const f = c.feeds[+b.dataset.fedit], v = await feedDialog(f); if (!v) return;
    if (v === 'remove') { if (await confirmBox(`Remove the feed ${f.name}?`, 'Remove')) { c.feeds.splice(c.feeds.indexOf(f), 1); saveConf('remove feed ' + f.name); } return; }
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
      snack('Started. What it changes is listed on GitHub', 10000, onGitHub('release.yml'), 'info');
    } catch (e) { snack('Could not start: ' + e.message); }
  };
}
