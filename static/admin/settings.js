/* Settings: Blogger's settings page. Everything is kept in data/settings.json; settings that change
   this site are also written where the site reads them (hugo.toml, static/robots.txt, ads.txt, CNAME,
   redirects.json, favicon.ico) or applied through GitHub (HTTPS, collaborators). */
'use strict';
const DEFAULT_ROBOTS = 'User-agent: Mediapartners-Google\nDisallow:\n\nUser-agent: *\nDisallow: /search\nAllow: /\n\nSitemap: ' + SITE + '/sitemap.xml\n';
const ROBOT_TAGS = ['all', 'noindex', 'nofollow', 'none', 'noarchive', 'nosnippet', 'noodp', 'notranslate', 'noimageindex'];

async function settingsView() {
  loading();
  const [S, hugo, robots, ads, cname, redirects, pages, collabs, invites, hasLogin] = await Promise.all([
    loadSettings(true), getFile('hugo.toml'), getFile('static/robots.txt'), getFile('static/ads.txt'), getFile('static/CNAME'), getFile('static/redirects.json'),
    gh(`${R()}/pages`).catch(() => null), gh(`${R()}/collaborators?per_page=100`).catch(() => []), gh(`${R()}/invitations`).catch(() => []), getFile(LOGIN_FILE).then(Boolean).catch(() => false)]);
  const T = k => tomlGet(hugo.text, k), TP = k => tomlGet(hugo.text, k, 'params');
  let redir = []; try { redir = JSON.parse(redirects ? redirects.text : '[]').filter(r => r.from !== '/example-old-path.html'); } catch (e) {}
  const domain = (cname && cname.text.trim()) || '';
  const pager = tomlGet(hugo.text, 'pagerSize', 'pagination') || 12;
  const others = collabs.filter(c => c.login !== (me && me.login));
  const row = (id, k, v, o = {}) => `<div class="sr${o.dis ? ' dis' : ''}${o.static ? ' static' : ''}" data-row="${id}"><div class="txt"><div class="k">${k}${o.after || ''}</div>${v !== undefined && v !== '' ? `<div class="v">${v}</div>` : ''}</div>${o.sw ? swHTML('sw-' + id, o.sw[0], o.dis || o.sw[1]) : ''}</div>`;
  const link = (id, text) => `<div class="sr" data-row="${id}"><div class="txt"><div class="k lnk">${text}</div></div></div>`;
  const yn = b => b;
  $('#main').innerHTML = cardify(`<div class="set">
    <h3>Basic</h3>
    ${row('title', 'Title', esc(S.title || T('title')))}
    ${row('description', 'Description', esc(S.description || ''))}
    ${row('hometitle', 'Home page title', esc(TP('homeTitle') || ''))}
    ${row('language', 'Blog language', esc(langName(S.language || T('locale') || 'en')))}
    ${row('adult', 'Adult content', 'Show warning to blog readers', { sw: [yn(S.adultContent)] })}
    ${row('analytics', 'Google Analytics Measurement ID', esc(S.analyticsId || ''))}
    ${row('goatcounter', 'Visitor statistics (GoatCounter site code)', esc(TP('goatcounter') || 'Off'))}
    ${row('favicon', 'Favicon', '', { after: `<img class="fav" src="/favicon.ico?ts=${Date.now()}" alt="">` })}
    <hr>
    <h3 id="set-privacy">Privacy</h3>
    ${row('searchable', 'Visible to search engines', 'Allow search engines to find your blog', { sw: [S.searchable !== false] })}
    <hr>
    <h3>Publishing</h3>
    ${row('address', 'Blog address', esc(domain || `${cfg.owner.toLowerCase()}.github.io/${cfg.repo}`), { static: true })}
    ${row('domain', 'Custom domain', esc(domain))}
    <hr>
    <h3>HTTPS</h3>
    ${row('https', 'HTTPS redirect', 'Ensure that visits to HTTP redirect to HTTPS', { sw: [pages ? !!pages.https_enforced : S.httpsRedirect !== false, !pages] })}
    <hr>
    <h3>Permissions</h3>
    ${row('admins', 'Blog admins and authors', esc((me ? me.login : '') + (others.length ? ` and ${others.length} more` : '')))}
    ${row('pending', 'Pending author invites', invites.length ? esc(invites.map(i => i.invitee ? i.invitee.login : i.email).join(', ')) : 'No pending invites')}
    ${row('invite', 'Invite more authors', '')}
    ${row('reader', 'Reader access', 'Public')}
    <hr>
    <h3>Posts</h3>
    ${row('maxposts', 'Max posts shown on main page', pager + ' posts')}
    ${row('labelsize', 'Posts per label, search and archive page', esc(String(TP('labelPageSize') || 20)) + ' posts')}
    ${row('template', 'Post template (optional)', S.postTemplate ? esc(plainText(S.postTemplate).slice(0, 80)) + '…' : '')}
    ${row('lightbox', 'Image lightbox', 'Showcase images in overlay on top of post', { sw: [S.lightbox !== false] })}
    ${row('lazy', 'Lazy load images', 'Load images individually as the reader scrolls down the page', { sw: [!!S.lazyLoad] })}
    <hr>
    <h3>Comments</h3>
    ${row('cloc', 'Comments imported from Blogger', S.commentLocation === 'Hide' ? 'Hidden' : 'Shown')}
    ${row('cdisqus', 'Who can comment, moderation and spam', 'Managed in Disqus')}
    ${row('cmsg', 'Comment form message', esc(S.commentMessage || ''))}
    ${row('disqus', 'Disqus shortname', esc(TP('disqusShortname') || ''))}
    <hr>
    <h3>Formatting</h3>
    ${row('tz', 'Time zone', esc(tzLabel(S.timeZone || T('timeZone'))))}
    ${row('tsf', 'Timestamp format', esc(S.timestampFormat))}
    ${row('ctf', 'Comment timestamp format', esc(S.commentTimestampFormat))}
    <hr>
    <h3>Meta tags</h3>
    ${row('sdon', 'Enable search description', '', { sw: [S.searchDescriptionEnabled !== false] })}
    ${row('sd', 'Search description', esc(TP('description') || ''), { dis: S.searchDescriptionEnabled === false })}
    <hr>
    <h3>Errors and redirects</h3>
    ${row('c404', 'Custom 404', S.custom404 ? esc(plainText(S.custom404).slice(0, 80)) : '')}
    ${row('redir', 'Custom redirects', redir.length ? redir.length + ' item' + (redir.length > 1 ? 's' : '') : 'no items')}
    <hr>
    <h3>Crawlers and indexing</h3>
    ${row('wellknown', 'Custom .well-known resources', 'no items')}
    ${row('robotson', 'Enable custom robots.txt', '', { sw: [S.customRobotsEnabled !== false] })}
    ${row('robots', 'Custom robots.txt', '', { dis: S.customRobotsEnabled === false })}
    ${row('rhon', 'Enable custom robots header tags', '', { sw: [!!S.customRobotsHeaderEnabled] })}
    ${row('rhome', 'Home page tags', S.customRobotsHeaderEnabled ? esc((S.robotsHome || ['all']).join(', ')) : '', { dis: !S.customRobotsHeaderEnabled })}
    ${row('rarch', 'Archive and search page tags', S.customRobotsHeaderEnabled ? esc((S.robotsArchive || ['noindex']).join(', ')) : '', { dis: !S.customRobotsHeaderEnabled })}
    ${row('rpost', 'Post and page tags', S.customRobotsHeaderEnabled ? esc((S.robotsPost || ['all']).join(', ')) : '', { dis: !S.customRobotsHeaderEnabled })}
    ${link('gsc', 'Google Search Console')}
    <hr>
    <h3>Monetization</h3>
    ${row('adson', 'Enable custom ads.txt', '', { sw: [S.customAdsEnabled !== false && !!ads] })}
    ${row('ads', 'Custom ads.txt', '', { dis: !(S.customAdsEnabled !== false && ads) })}
    <hr>
    <h3>Manage Blog</h3>
    ${row('import', 'Import content', '')}
    ${row('backup', 'Back up content', '')}
    ${link('videos', 'Videos from your blog')}
    ${link('media', 'Media from your blog')}
    ${row('mediabase', 'Media site address', esc(TP('mediaBase') || ''))}
    ${row('hugo', 'All site configuration (hugo.toml)', 'Edit the configuration file directly')}
    ${row('remove', 'Remove your blog', '')}
    <hr>
    <h3>Site feed</h3>
    ${row('feed', 'Allow blog feed', esc(S.feedBlog || 'Full'))}
    ${row('feedredir', 'Post feed redirect URL', esc(S.feedRedirect || ''))}
    ${row('feedfoot', 'Post feed footer', S.feedFooter ? esc(plainText(S.feedFooter).slice(0, 80)) : '')}
    <hr>
    <h3>General</h3>
    ${link('editprofile', 'Edit Profile')}
    ${link('viewprofile', 'View Profile')}
    <hr>
    <h3>Admin sign-in</h3>
    ${row('signin', 'Email and password', hasLogin ? 'Set up. Sign in with your email and password on any device.' : 'Not set up: the sign-in page asks for a GitHub token.')}
    ${row('allowed', 'Only allow this GitHub account (on this device)', esc(cfg.allowed || (me && me.login) || ''))}
  </div>`);
  const ctx = { S, hugo, robots, ads, domain, pages, redir, pager, others, invites, hasLogin };
  $$('.sr', $('#main')).forEach(r => {
    const id = r.dataset.row, sw = $('#sw-' + id, r);
    if (sw) { sw.onchange = () => settingToggle(id, sw.checked, ctx).catch(e => { snack('Could not save: ' + e.message, 8000); sw.checked = !sw.checked; }); r.onclick = e => { if (!e.target.closest('.sw') && !sw.disabled && !r.classList.contains('dis')) { sw.checked = !sw.checked; sw.onchange(); } }; return; }
    if (r.classList.contains('dis') || r.classList.contains('static')) return;
    r.onclick = () => settingEdit(id, ctx).catch(e => snack('Could not save: ' + e.message, 8000));
  });
}
function cardify(h) { // Blogger's flat sections -> rounded cards
  const parts = h.replace(/<hr>\s*/g, '').split(/(?=<h3[ >])/);
  const head = parts.shift();
  parts[parts.length - 1] = parts[parts.length - 1].replace(/<\/div>\s*$/, '');
  return head + parts.map(x => `<section class="scard">${x}</section>`).join('') + '</div>';
}
function langName(code) { try { return new Intl.DisplayNames(['en'], { type: 'language' }).of(code); } catch (e) { return code; } }
function tzLabel(tz) {
  try { const off = new Intl.DateTimeFormat('en-US', { timeZone: tz, timeZoneName: 'longOffset' }).formatToParts(new Date()).find(p => p.type === 'timeZoneName').value.replace('GMT', '');
    return `(GMT${off || '+00:00'}) ${tz.split('/').pop().replace(/_/g, ' ')} Time`; } catch (e) { return tz; }
}
/* ---------- small dialogs ---------- */
async function textDialog(title, value, o = {}) {
  let out = null;
  const ok = await dialog({ title, wide: o.wide, body: (o.intro ? `<p class="dtxt">${o.intro}</p>` : '') + mfHTML('tdv', o.label || '', value || '', { textarea: o.textarea, rows: o.rows || 1, max: o.max, cls: o.mono ? 'mono' : '', type: o.type, ph: o.ph }),
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { out = $('#tdv', sc).value; if (o.validate) { const err = o.validate(out); if (err) { snack(err, 4000, null, 'warn'); return false; } } return true; } }], onOpen: wireFields });
  return ok ? out : null;
}
async function choiceDialog(title, opts, cur, intro) {
  let out = null;
  const ok = await dialog({ title, body: (intro ? `<p class="dtxt">${intro}</p>` : '') + opts.map(o => radioHTML('cdv', o[0], o[1], o[0] === cur)).join(''),
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { const r = $('input[name=cdv]:checked', sc); out = r && r.value; return !!out; } }] });
  return ok ? out : null;
}
async function multiDialog(title, opts, cur) {
  let out = null;
  const ok = await dialog({ title, body: opts.map(o => `<label class="radio"><input type="checkbox" value="${o}"${cur.includes(o) ? ' checked' : ''}><span>${o}</span></label>`).join(''),
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { out = $$('input:checked', sc).map(i => i.value); return true; } }] });
  return ok ? out : null;
}
const infoDialog = (title, html) => dialog({ title, body: `<div class="dtxt">${html}</div>`, actions: [{ label: 'Close', value: true, acc: true }] });
async function hugoEdit(fn) { const h = await getFile('hugo.toml'); const t = fn(h.text); return t !== h.text ? [{ path: 'hugo.toml', text: t }] : []; }

/* ---------- toggles (saved immediately, as in Blogger) ---------- */
async function settingToggle(id, on, ctx) {
  const S = ctx.S, saveS = (patch, desc, extra) => saveSettings(patch, desc, extra).then(() => snack('Saved'));
  switch (id) {
    case 'adult': return saveS({ adultContent: on }, `Settings: adult content warning ${on ? 'on' : 'off'}`);
    case 'searchable': return saveS({ searchable: on }, `Settings: visible to search engines ${on ? 'on' : 'off'}`);
    case 'https':
      await gh(`${R()}/pages`, { method: 'PUT', body: JSON.stringify({ https_enforced: on }) });
      await saveSettings({ httpsRedirect: on }, `Settings: HTTPS redirect ${on ? 'on' : 'off'}`); return snack('Saved');
    case 'lightbox': return saveS({ lightbox: on }, 'Settings: image lightbox');
    case 'lazy': return saveS({ lazyLoad: on }, 'Settings: lazy load images');
    case 'sdon': await saveS({ searchDescriptionEnabled: on }, 'Settings: search description'); return settingsView();
    case 'robotson': {
      const extra = on ? [] : [{ path: 'static/robots.txt', text: DEFAULT_ROBOTS }];
      await saveS({ customRobotsEnabled: on }, `Settings: custom robots.txt ${on ? 'on' : 'off'}`, extra); return settingsView();
    }
    case 'rhon': await saveS({ customRobotsHeaderEnabled: on }, 'Settings: custom robots header tags'); return settingsView();
    case 'adson': {
      const extra = on ? [{ path: 'static/ads.txt', text: S.adsTxt || (ctx.ads ? ctx.ads.text : '') }] : (ctx.ads ? [{ path: 'static/ads.txt', delete: true }] : []);
      if (on && !extra[0].text.trim()) { await saveSettings({ customAdsEnabled: true }, 'Settings: custom ads.txt on'); return settingEdit('ads', ctx); }
      await saveS(on ? { customAdsEnabled: true } : { customAdsEnabled: false, adsTxt: ctx.ads ? ctx.ads.text : S.adsTxt }, `Settings: custom ads.txt ${on ? 'on' : 'off'}`, extra); return settingsView();
    }
  }
}
/* ---------- rows that open a dialog ---------- */
async function settingEdit(id, ctx) {
  const S = ctx.S;
  const done = async (patch, desc, extra) => { await saveSettings(patch, desc, extra); snack('Saved'); settingsView(); };
  switch (id) {
    case 'title': {
      const v = await textDialog('Title', S.title, { max: 100 }); if (v == null || !v.trim()) return;
      const extra = await hugoEdit(t => tomlSet(t, 'title', v.trim()));
      const L = await loadLayout(true); const h = L.data.sections.flatMap(s => s.widgets).find(w => w.type === 'Header');
      if (h) { h.title = v.trim() + ' (Header)'; extra.push({ path: 'data/layout.json', text: JSON.stringify(L.data, null, 1) + '\n' }); }
      return done({ title: v.trim() }, 'Settings: blog title', extra);
    }
    case 'hometitle': case 'goatcounter': case 'labelsize': case 'disqus': case 'mediabase': {
      const key = { hometitle: 'homeTitle', goatcounter: 'goatcounter', labelsize: 'labelPageSize', disqus: 'disqusShortname', mediabase: 'mediaBase' }[id];
      const title = { hometitle: 'Home page title', goatcounter: 'GoatCounter site code', labelsize: 'Posts per label, search and archive page', disqus: 'Disqus shortname', mediabase: 'Media site address' }[id];
      const intro = { hometitle: 'The browser tab title of the home page.', goatcounter: 'The part before .goatcounter.com. Empty turns visitor counting off.', labelsize: 'Blogger shows 20.', disqus: 'New comments use this Disqus site.', mediabase: 'Where uploaded images and the search index are served from.' }[id];
      const cur = tomlGet(ctx.hugo.text, key, 'params');
      const v = await textDialog(title, cur == null ? '' : String(cur), { intro, type: id === 'labelsize' ? 'number' : id === 'mediabase' ? 'url' : 'text' }); if (v == null) return;
      const val = id === 'labelsize' ? (parseInt(v, 10) || 20) : v.trim();
      await commit(await hugoEdit(t => tomlSet(t, key, val, 'params')), 'Settings: ' + title.toLowerCase()); snack('Saved'); return settingsView();
    }
    case 'hugo': { view.tfile = THEME_FILES.findIndex(t => t[1] === 'hugo.toml'); location.hash = 'theme/edit'; return; }
    case 'description': { const v = await textDialog('Description', S.description, { textarea: true, max: 500 }); if (v == null) return; return done({ description: v.trim() }, 'Settings: blog description'); }
    case 'language': {
      const langs = ['en', 'hi', 'bn', 'ta', 'te', 'mr', 'gu', 'kn', 'ml', 'pa', 'ur', 'ar', 'de', 'es', 'fr', 'id', 'it', 'ja', 'ko', 'nl', 'pl', 'pt', 'ru', 'tr', 'vi', 'zh'];
      const v = await choiceDialog('Blog language', langs.map(l => [l, langName(l)]), S.language || 'en'); if (!v) return;
      return done({ language: v }, 'Settings: blog language', await hugoEdit(t => tomlSet(t, 'locale', v)));
    }
    case 'analytics': { const v = await textDialog('Google Analytics Measurement ID', S.analyticsId, { ph: 'G-XXXXXXXXXX', validate: x => x && !/^(G|UA)-[\w-]+$/.test(x.trim()) ? 'That is not a Measurement ID (G-XXXXXXXXXX)' : '' }); if (v == null) return; return done({ analyticsId: v.trim() }, 'Settings: Google Analytics ID'); }
    case 'favicon': {
      const file = await new Promise(res => { const i = document.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.onchange = () => res(i.files[0]); i.click(); });
      if (!file) return;
      const img = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = URL.createObjectURL(file); });
      const s = Math.min(img.naturalWidth, img.naturalHeight);
      const png = n => { const c = document.createElement('canvas'); c.width = c.height = n; c.getContext('2d').drawImage(img, (img.naturalWidth - s) / 2, (img.naturalHeight - s) / 2, s, s, 0, 0, n, n); return c.toDataURL('image/png').split(',')[1]; };
      const files = [['favicon.ico', 64], ['brand/favicon-16x16.png', 16], ['brand/favicon-32x32.png', 32], ['brand/favicon-96x96.png', 96], ['brand/android-icon-192x192.png', 192], ['brand/Optimised/favicon-64X64.ico', 64], ['brand/Optimised/icons/favicon-32x32.png', 32], ['brand/Optimised/icons/favicon-96x96.png', 96]]
        .concat([57, 60, 72, 76, 114, 120, 152, 180].map(n => [`brand/apple-icon-${n}x${n}.png`, n]), [57, 72, 76, 114, 120, 144, 152, 180].map(n => [`brand/Optimised/icons/apple-icon-${n}x${n}.png`, n]));
      await commit(files.map(([f, n]) => ({ path: 'static/' + f, base64: png(n) })), 'Settings: favicon'); snack('Favicon saved. It shows after the next rebuild.'); return;
    }
    case 'domain': {
      const v = await textDialog('Custom domain', ctx.domain, { intro: `Your blog is served by GitHub Pages. The domain's DNS needs a CNAME record pointing to <b>${esc(cfg.owner.toLowerCase())}.github.io</b>.`, ph: 'blog.example.com', validate: x => x && !/^[a-z0-9.-]+\.[a-z]{2,}$/i.test(x.trim()) ? 'Enter a domain like blog.example.com' : '' });
      if (v == null) return;
      await commit([v.trim() ? { path: 'static/CNAME', text: v.trim() + '\n' } : { path: 'static/CNAME', delete: true }], 'Settings: custom domain ' + (v.trim() || '(removed)'));
      snack('Saved'); return settingsView();
    }
    case 'admins': return infoDialog('Blog admins and authors', `<table class="list">${[me].concat(ctx.others).filter(Boolean).map(c => `<tr><td><span class="avatar" style="display:inline-grid;width:28px;height:28px;vertical-align:middle;margin-right:10px">${c.avatar_url ? `<img src="${esc(c.avatar_url)}">` : ''}</span>${esc(c.login)}</td><td class="r">${c.login === me.login ? 'Admin (you)' : (c.role_name || 'Author')}</td></tr>`).join('')}</table>`);
    case 'pending': return infoDialog('Pending author invites', ctx.invites.length ? ctx.invites.map(i => esc(i.invitee ? i.invitee.login : i.email)).join('<br>') : 'No pending invites');
    case 'invite': {
      const v = await textDialog('Invite more authors', '', { label: 'GitHub username', intro: 'Authors are GitHub accounts with write access to the blog repository. They sign in to this admin with their own GitHub token.' });
      if (!v || !v.trim()) return;
      await gh(`${R()}/collaborators/${encodeURIComponent(v.trim())}`, { method: 'PUT', body: JSON.stringify({ permission: 'push' }) });
      snack('Invitation sent to ' + v.trim()); return settingsView();
    }
    case 'reader': return infoDialog('Reader access', 'Public: anyone can read this blog. A private blog is not possible on free GitHub Pages hosting (the repository and site are public).');
    case 'maxposts': {
      const v = await textDialog('Max posts shown on main page', String(ctx.pager), { type: 'number', validate: x => !(parseInt(x, 10) > 0) ? 'Enter a number' : '' }); if (v == null) return;
      await commit(await hugoEdit(t => tomlSet(t, 'pagerSize', parseInt(v, 10), 'pagination')), 'Settings: posts on main page ' + v); snack('Saved'); return settingsView();
    }
    case 'template': { const v = await textDialog('Post template (optional)', S.postTemplate, { textarea: true, rows: 8, mono: true, wide: true, intro: 'New posts start with this HTML.' }); if (v == null) return; return done({ postTemplate: v }, 'Settings: post template'); }
    case 'cloc': { const v = await choiceDialog('Comment location', [['Embedded', 'Show'], ['Hide', 'Hide']], S.commentLocation === 'Hide' ? 'Hide' : 'Embedded', 'Controls the Blogger comment section under posts (imported comments and the "Post a Comment" button). <b>Hide</b> removes it from every post. Disqus comments are the Article Footer gadget in Layout.'); if (!v) return; return done({ commentLocation: v }, 'Settings: comment location'); }
    case 'cmsg': { const v = await textDialog('Comment form message', S.commentMessage, { textarea: true, rows: 3 }); if (v == null) return; return done({ commentMessage: v }, 'Settings: comment form message'); }
    case 'tz': {
      const zones = (Intl.supportedValuesOf ? Intl.supportedValuesOf('timeZone') : ['Asia/Kolkata', 'UTC']);
      let out = null;
      const ok = await dialog({ title: 'Time zone', body: `<div class="mf"><select id="tzs">${zones.map(z => `<option value="${z}"${z === S.timeZone ? ' selected' : ''}>${esc(tzLabel(z))}</option>`).join('')}</select></div>`, actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { out = $('#tzs', sc).value; return true; } }] });
      if (!ok) return; return done({ timeZone: out }, 'Settings: time zone ' + out, await hugoEdit(t => tomlSet(t, 'timeZone', out)));
    }
    case 'tsf': { const v = await choiceDialog('Timestamp format', ['November 28, 2026', '28 November 2026', '11/28/2026', '28/11/2026', '1:44 PM', '13:44', 'Saturday, November 28, 2026'].map(x => [x, x]), S.timestampFormat); if (!v) return; return done({ timestampFormat: v }, 'Settings: timestamp format'); }
    case 'ctf': { const v = await choiceDialog('Comment timestamp format', ['November 28, 2026 at 1:44 PM', '28 November 2026 at 13:44', '11/28/2026 1:44 PM', '28/11/2026 13:44'].map(x => [x, x]), S.commentTimestampFormat); if (!v) return; return done({ commentTimestampFormat: v }, 'Settings: comment timestamp format'); }
    case 'sd': {
      const v = await textDialog('Search description', tomlGet(ctx.hugo.text, 'description', 'params'), { textarea: true, max: 150, intro: "Shown by search engines for your blog's home page." }); if (v == null) return;
      await commit(await hugoEdit(t => tomlSet(t, 'description', v.trim(), 'params')), 'Settings: search description'); snack('Saved'); return settingsView();
    }
    case 'c404': { const v = await textDialog('Custom 404', S.custom404, { textarea: true, rows: 5, mono: true, wide: true, intro: 'HTML shown on the "page not found" page instead of the standard message. Leave empty for the theme\'s own message.' }); if (v == null) return; return done({ custom404: v }, 'Settings: custom 404'); }
    case 'redir': return redirectsDialog(ctx);
    case 'wellknown': return infoDialog('Custom .well-known resources', 'Files under <code>static/.well-known/</code> in the repository are served at <code>/.well-known/</code>. Add them on GitHub.');
    case 'robots': {
      const v = await textDialog('Custom robots.txt', ctx.robots ? ctx.robots.text : DEFAULT_ROBOTS, { textarea: true, rows: 8, mono: true, wide: true }); if (v == null) return;
      await commit([{ path: 'static/robots.txt', text: v.replace(/\s*$/, '\n') }], 'Settings: custom robots.txt'); snack('Saved'); return settingsView();
    }
    case 'rhome': case 'rarch': case 'rpost': {
      const key = { rhome: 'robotsHome', rarch: 'robotsArchive', rpost: 'robotsPost' }[id];
      const v = await multiDialog({ rhome: 'Home page tags', rarch: 'Archive and search page tags', rpost: 'Post and page tags' }[id], ROBOT_TAGS, S[key] || []); if (!v) return;
      return done({ [key]: v }, 'Settings: robots header tags');
    }
    case 'gsc': return window.open('https://search.google.com/search-console?resource_id=' + encodeURIComponent(SITE + '/'), '_blank');
    case 'ads': {
      const v = await textDialog('Custom ads.txt', ctx.ads ? ctx.ads.text : (S.adsTxt || ''), { textarea: true, rows: 6, mono: true, wide: true }); if (v == null) return;
      await saveSettings({ customAdsEnabled: true, adsTxt: v }, 'Settings: custom ads.txt', [{ path: 'static/ads.txt', text: v.replace(/\s*$/, '\n') }]); snack('Saved'); return settingsView();
    }
    case 'import': return infoDialog('Import content', 'To import a Blogger export (Google Takeout), put it in <code>legacy/blogger/</code>, copy <code>migrate.py</code> from <code>legacy/archive/blogger-import-tools/</code> back to <code>tools/</code> and run it there. It rewrites <code>content/posts</code>, so commit your edits first.');
    case 'backup': {
      const go = await dialog({ title: 'Back up content', body: '<p class="dtxt">Everything (posts, pages, images, theme, settings) is in the GitHub repository.</p>', actions: [{ label: 'Close', value: false }, { label: 'Download', value: true, acc: true }] });
      return go && window.open(`https://github.com/${cfg.owner}/${cfg.repo}/archive/refs/heads/${cfg.branch}.zip`, '_blank');
    }
    case 'videos': return window.open(`https://github.com/search?q=repo%3A${encodeURIComponent(cfg.owner + '/' + cfg.repo)}+youtube.com%2Fembed&type=code`, '_blank');
    case 'media': return window.open(cfg.media ? `https://github.com/${cfg.media}/tree/main/uploads` : `https://github.com/${cfg.owner}/${cfg.repo}/tree/${cfg.branch}/static/images`, '_blank');
    case 'remove': return infoDialog('Remove your blog', `To take the blog offline, unpublish it in the repository's <a href="https://github.com/${esc(cfg.owner)}/${esc(cfg.repo)}/settings/pages" target="_blank">Pages settings</a>. The posts stay in the repository.`);
    case 'feed': { const v = await choiceDialog('Allow blog feed', [['Full', 'Full'], ['Until Jump Break', 'Until Jump Break'], ['Short', 'Short'], ['None', 'None']], S.feedBlog); if (!v) return; return done({ feedBlog: v }, 'Settings: blog feed'); }
    case 'cdisqus': if (dqCreds()) { location.hash = 'comments'; return; } return window.open(`https://${tomlGet(ctx.hugo.text, 'disqusShortname', 'params') || 'disqus'}.disqus.com/admin/settings/community/`, '_blank');
    case 'feedredir': { const v = await textDialog('Post feed redirect URL', S.feedRedirect, { type: 'url', ph: 'https://', intro: 'Feed readers that look for this blog\'s feed are pointed to this address. The feed at /feeds/posts/default stays available.' }); if (v == null) return; return done({ feedRedirect: v.trim() }, 'Settings: feed redirect'); }
    case 'feedfoot': { const v = await textDialog('Post feed footer', S.feedFooter, { textarea: true, rows: 4 }); if (v == null) return; return done({ feedFooter: v }, 'Settings: feed footer'); }
    case 'editprofile': {
      const h = await getFile('hugo.toml'); let out = null;
      const ok = await dialog({ title: 'Edit Profile', body: mfHTML('epn', 'Display name', tomlGet(h.text, 'author', 'params') || '') + mfHTML('epu', 'Profile link', tomlGet(h.text, 'authorProfile', 'params') || '', { type: 'url' }),
        actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { out = [$('#epn', sc).value.trim(), $('#epu', sc).value.trim()]; return !!out[0]; } }], onOpen: wireFields });
      if (!ok) return;
      await commit([{ path: 'hugo.toml', text: tomlSet(tomlSet(h.text, 'author', out[0], 'params'), 'authorProfile', out[1], 'params') }], 'Settings: profile'); snack('Saved'); return;
    }
    case 'viewprofile': { const h = await getFile('hugo.toml'); return window.open(tomlGet(h.text, 'authorProfile', 'params') || SITE, '_blank'); }
    case 'signin': return loginSetupDialog(ctx.hasLogin);
    case 'allowed': { const v = await textDialog('Only allow this GitHub account', cfg.allowed || (me && me.login) || '', { intro: 'Checked on this device only. Real protection comes from the token: only accounts with write access to the repository can save anything.' }); if (v == null) return; cfg.allowed = v.trim(); localStorage.setItem(CFG_KEY, JSON.stringify(cfg)); snack('Saved'); return settingsView(); }
  }
}
async function redirectsDialog(ctx) {
  let list = ctx.redir.slice();
  const rowH = (r, i) => `<div style="display:flex;gap:10px;align-items:center" data-r="${i}"><div class="mf" style="flex:1;margin:4px 0"><input data-k="from" value="${esc(r.from || '')}" placeholder="/old/path.html"></div>${ic('chevron_right')}<div class="mf" style="flex:1;margin:4px 0"><input data-k="to" value="${esc(r.to || '')}" placeholder="/new/path.html"></div><button class="ib" data-del="${i}">${ic('close')}</button></div>`;
  let out = null;
  const ok = await dialog({ title: 'Custom redirects', wide: true, body: `<p class="dtxt">A redirect page is made at each "from" address. Use paths on this blog.</p><div id="rdl">${list.map(rowH).join('')}</div>${addBtn('rdadd', 'New redirect')}`,
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { out = $$('[data-r]', sc).map(r => ({ from: $('[data-k=from]', r).value.trim(), to: $('[data-k=to]', r).value.trim() })).filter(r => r.from && r.to);
      const bad = out.find(r => !r.from.startsWith('/')); if (bad) { snack('Each "from" must start with /'); return false; } return true; } }],
    onOpen: sc => { $('#rdadd', sc).onclick = () => $('#rdl', sc).insertAdjacentHTML('beforeend', rowH({}, 'n')); $('#rdl', sc).onclick = e => { const d = e.target.closest('[data-del]'); if (d) d.closest('[data-r]').remove(); }; } });
  if (!ok) return;
  await commit([{ path: 'static/redirects.json', text: JSON.stringify(out, null, 2) + '\n' }], 'Settings: custom redirects'); snack('Saved'); settingsView();
}
async function loginSetupDialog(has) {
  let v = null;
  const res = await dialog({ title: 'Email and password', body: `<p class="dtxt">Your GitHub token is locked with this email and password and saved in the repository, so you can sign in with them on any device. Use a long password (12+ characters) that you don't use anywhere else.</p>
      ${mfHTML('semail', 'Email', '', { type: 'email' })}${mfHTML('spw', 'Password', '', { type: 'password' })}${mfHTML('spw2', 'Repeat password', '', { type: 'password' })}`,
    actions: [].concat(has ? [{ label: 'Remove', value: 'remove', left: true }] : [], [{ label: 'Cancel', value: null }, { label: 'Save', value: 'save', acc: true, check: sc => {
      v = { e: $('#semail', sc).value.trim(), p: $('#spw', sc).value, p2: $('#spw2', sc).value };
      if (!/^[^@\s]+@[^@\s]+$/.test(v.e)) { snack('Enter a valid email.'); return false; }
      if (v.p.length < 12) { snack('Use a password of at least 12 characters.'); return false; }
      if (v.p !== v.p2) { snack('The passwords do not match.'); return false; }
      return true; } }]), onOpen: sc => { wireFields(sc); $('#semail', sc).autocomplete = 'username'; $('#spw', sc).autocomplete = 'new-password'; } });
  if (res === 'remove') {
    if (!await confirmBox('Remove the email and password sign-in? The sign-in page will ask for a GitHub token again.', 'Remove')) return;
    await commit([{ path: LOGIN_FILE, delete: true }], 'Remove the email and password sign-in for the admin.'); snack('Removed'); return settingsView();
  }
  if (res !== 'save') return;
  snack('Saving…', 0);
  const text = await sealLogin(v.e, v.p, { token, owner: cfg.owner, repo: cfg.repo, branch: cfg.branch, media: cfg.media || '', disqus: dqCreds() || undefined });
  await commit([{ path: LOGIN_FILE, text }], 'Set up the email and password sign-in for the admin.');
  snack('Saved. The new sign-in works once the blog has rebuilt (a few minutes).', 6000); settingsView();
}
