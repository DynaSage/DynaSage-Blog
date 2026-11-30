/* Layout: Blogger's gadget editor over data/layout.json (sections and gadgets of the original theme).
   HTML/JavaScript and Text gadget content: snippets/widget-<ID>.html (inserted verbatim by the blog). */
'use strict';
const GTYPE = { Header: 'Page Header', HTML: 'HTML/JavaScript', FeaturedPost: 'Featured Post', Blog: 'Blog Posts', Profile: 'Profile', PopularPosts: 'Popular Posts', Label: 'Labels',
  Translate: 'Translate', Image: 'Image', LinkList: 'Link List', Text: 'Text', TextList: 'List', BlogSearch: 'Blog Search', BlogArchive: 'Blog Archive', PageList: 'Pages',
  Stats: "Blog's stats", ContactForm: 'Contact Form', Followers: 'Followers', Feed: 'Feed', Subscribe: 'Subscription Links', Attribution: 'Attribution', ReportAbuse: 'Report Abuse',
  Wikipedia: 'Wikipedia', BlogList: 'Blog List', AdSense: 'AdSense' };
/* Add a Gadget list, in Blogger's order (own icons; Blogger's "Logo" gadget is left out: it is Blogger branding) */
const GPICK = [
  ['AdSense', 'Earn revenue by displaying relevant ads on your blog.', 'attach_money', '#f4b400'],
  ['FeaturedPost', 'Highlight a special post on your blog.', 'article', '#9e9e9e'],
  ['BlogSearch', 'Let visitors search your blog.', 'search', '#4285f4'],
  ['HTML', 'Add third-party functionality or other code to your blog.', 'code', '#f4b400'],
  ['Profile', 'Display information about yourself to your visitors.', 'person', '#4285f4'],
  ['BlogArchive', 'Make it easy for visitors to navigate your blog with links to older posts.', 'expand_more', '#4285f4'],
  ['Header', "Display your blog's title and description.", 'web', '#db4437'],
  ['Followers', 'Displays a list of users who follow your blog', 'people', '#0f9d58'],
  ['Image', 'Add an image from your computer, or from somewhere else on the web.', 'image', '#4285f4'],
  ['Label', 'Show all the labels of posts in your blog.', 'label', '#f4b400'],
  ['PageList', 'Display a list of stand-alone pages on your blog.', 'filter_none', '#db4437'],
  ['LinkList', 'Display a collection of your favorite sites, blogs, or web pages for your visitors.', 'link', '#4285f4'],
  ['Text', 'Add a text message to your blog.', 'text_fields', '#757575'],
  ['PopularPosts', 'Display a list of the most popular posts from your blog.', 'trending_up', '#db4437'],
  ['Stats', 'Display the number of pageviews to your blog.', 'insert_chart', '#0f9d58'],
  ['BlogList', 'Show off what you read with a blogroll of your favorite blogs.', 'list', '#f4b400'],
  ['Feed', 'Add content from an RSS or Atom feed to your blog.', 'rss_feed', '#f4b400'],
  ['Subscribe', 'Let your readers easily subscribe to your blog with popular feed readers', 'rss_feed', '#f4b400'],
  ['Translate', 'Let visitors translate your blog into different languages.', 'translate', '#4285f4'],
  ['TextList', 'Add a list of your favorite books, movies, or anything you like.', 'format_list_bulleted', '#4285f4'],
  ['ContactForm', 'Add a Contact Form to your Blog.', 'comment', '#4285f4'],
  ['Wikipedia', 'With this gadget you can quickly, conveniently and easily search on Wikipedia for articles or full text.', 'language', '#757575'],
  ['Attribution', "Display your blog's attribution data.", 'person', '#db4437'],
  ['ReportAbuse', 'Report inappropriate content.', 'error_outline', '#00acc1']];
const ADDABLE = new Set(['HTML', 'Text', 'Image', 'LinkList', 'TextList', 'FeaturedPost', 'Profile', 'PopularPosts', 'Label', 'Translate', 'BlogSearch', 'BlogArchive', 'PageList', 'Subscribe', 'BlogList']);
const THEME_HTML = { HTML4: 'posts', HTML2: 'posts', HTML3: 'posts' }; // the theme's own gadgets that only post pages show
/* The theme's #layout arrangement (body#layout rules in theme-layouts.xml) */
const LAYOUT_TREE = [['header', ['header-widget']], [null, ['large-ads']], ['mainContainer', [['mainbar', ['main-carousel', 'main-widget', 'add-widget']], ['sidebar', ['sidebar-widget', 'sidebar-sticky']]]], [null, ['nav-widget']]];
let LY = null; // working copy { data, dirty }
let popData = null, popList = [], popIdx = [], fpSel = { k: '', t: '' };
const fpKey = x => '/' + x.f.replace(/^content\//, '').replace(/\.html$/, ''); // the post's path for Hugo

async function layoutView() {
  loading();
  const lc = await loadLayout(true);
  LY = { data: JSON.parse(JSON.stringify(lc.data)), dirty: false };
  drawLayout();
  leaveGuard = async () => !LY.dirty || confirmBox('Discard the changes you made to the layout?', 'Discard');
}
function secById(id) { return LY.data.sections.find(s => s.id === id); }
function gName(w) { return w.title || GTYPE[w.type] || w.type; }
function drawLayout() {
  const used = new Set();
  const secHTML = id => { const s = secById(id); if (!s) return ''; used.add(id);
    const canAdd = s.showaddelement && (s.maxwidgets == null || s.widgets.length < s.maxwidgets);
    return `<div class="section" data-sec="${esc(id)}"><h4>${esc(id)}</h4>${canAdd ? `<div class="addg" data-add="${esc(id)}">${ic('add')}<span>Add a Gadget</span></div>` : ''}
      ${s.widgets.map(w => `<div class="gad${w.visible ? '' : ' off'}${w.type === 'Blog' ? ' tall' : ''}" id="${esc(w.id)}" data-w="${esc(w.id)}">
        ${w.locked ? '' : `<div class="grip" draggable="true" title="Drag to move">${ic('drag_indicator')}</div>`}
        <div class="gin">${w.type === 'Blog' ? '' : `<span class="eye" data-eye="${esc(w.id)}" title="${w.visible ? 'Hide' : 'Show'}">${ic(w.visible ? 'visibility' : 'visibility_off')}</span>`}
        <div class="gt"><b>${esc(gName(w))}</b><span>${esc((GTYPE[w.type] || w.type) + ' gadget')}</span></div>
        <button class="ib pen" data-edit="${esc(w.id)}" title="Edit">${ic('edit')}</button></div></div>`).join('')}</div>`; };
  const node = n => Array.isArray(n[1]) && Array.isArray(n[1][0]) ? `<div class="${n[0]}">${n[1].map(node).join('')}</div>`
    : n[0] ? `<div class="${n[0]}">${n[1].map(secHTML).join('')}</div>` : n[1].map(secHTML).join('');
  let html = LAYOUT_TREE.map(node).join('');
  html += LY.data.sections.filter(s => !used.has(s.id)).map(s => secHTML(s.id)).join('');
  shell(`<div class="lay-top"><div class="lay-intro">Add, remove and edit gadgets on your blog. Click and drag to rearrange gadgets. To change columns and widths, use the <a href="#theme/customize" id="tdLink">Theme Designer</a>.</div>
    <div class="lay-bar">${LY.dirty ? '<span class="lay-dirty">Unsaved changes</span>' : ''}<button class="ib" id="lyRevert" title="Discard changes">${ic('close')}</button><button class="ib" id="lyPrev" title="View blog">${ic('remove_red_eye')}</button><button class="ib${LY.dirty ? ' dirty' : ''}" id="lySave" title="Save arrangement">${ic('save')}</button></div></div>
    <div class="lay-wrap"><div id="layout">${html}</div></div>`, { still: LY.drawn });
  LY.drawn = true;
  $('#layout').onclick = e => {
    const eye = e.target.closest('[data-eye]'), pen = e.target.closest('[data-edit]'), add = e.target.closest('[data-add]');
    if (eye) { const w = findW(eye.dataset.eye).w; w.visible = !w.visible; LY.dirty = true; return drawLayout(); }
    if (pen) return configureGadget(pen.dataset.edit);
    if (add) return addGadget(add.dataset.add);
  };
  $('#lyRevert').onclick = async () => { if (!LY.dirty || await confirmBox('Discard the changes you made to the layout?', 'Discard')) { leaveGuard = null; layoutView(); } };
  $('#lyPrev').onclick = () => window.open(SITE + '/', '_blank');
  $('#lySave').onclick = () => saveLayout([], 'Save layout arrangement');
  wireDrag();
}
function findW(id) { for (const s of LY.data.sections) { const i = s.widgets.findIndex(w => w.id === id); if (i >= 0) return { s, i, w: s.widgets[i] }; } return null; }
async function saveLayout(extra, desc) {
  snack('Saving…', 0);
  try {
    await commit([{ path: 'data/layout.json', text: JSON.stringify(LY.data, null, 1) + '\n' }].concat(extra || []), desc);
    LY.dirty = false; layoutCache = { data: JSON.parse(JSON.stringify(LY.data)) };
    snack('Saved'); drawLayout(); return true;
  } catch (e) { snack('Could not save: ' + e.message, 8000); return false; }
}
/* drag and drop between sections (unlocked gadgets only, as in Blogger) */
function wireDrag() {
  let dragId = null;
  $$('.grip').forEach(g => {
    g.addEventListener('dragstart', e => { dragId = g.closest('.gad').dataset.w; e.dataTransfer.setData('text/plain', dragId); e.dataTransfer.effectAllowed = 'move'; setTimeout(() => g.closest('.gad').classList.add('dragging'), 0); });
    g.addEventListener('dragend', () => { $$('.dragging').forEach(x => x.classList.remove('dragging')); $$('.dropline').forEach(x => x.remove()); });
  });
  $$('#layout .section').forEach(secEl => {
    const target = () => { const s = secById(secEl.dataset.sec); return s; };
    secEl.addEventListener('dragover', e => {
      if (!dragId) return; const s = target(); const from = findW(dragId);
      if (!s.showaddelement || (from.s !== s && s.maxwidgets != null && s.widgets.length >= s.maxwidgets)) return;
      e.preventDefault(); $$('.dropline').forEach(x => x.remove());
      const cards = $$('.gad', secEl).filter(c => c.dataset.w !== dragId);
      const after = cards.find(c => { const r = c.getBoundingClientRect(); return e.clientY < r.top + r.height / 2; });
      const line = document.createElement('div'); line.className = 'dropline';
      if (after) after.before(line); else secEl.appendChild(line);
      secEl.dataset.dropBefore = after ? after.dataset.w : '';
    });
    secEl.addEventListener('drop', e => {
      if (!dragId) return; e.preventDefault();
      const s = target(), from = findW(dragId), before = secEl.dataset.dropBefore;
      const [w] = from.s.widgets.splice(from.i, 1);
      const bi = before ? s.widgets.findIndex(x => x.id === before) : -1;
      if (bi >= 0) s.widgets.splice(bi, 0, w); else s.widgets.push(w);
      dragId = null; LY.dirty = true; drawLayout();
    });
  });
}
/* ---------- Add a Gadget ---------- */
async function addGadget(secId) {
  const present = new Set(LY.data.sections.flatMap(s => s.widgets.map(w => w.type)));
  const single = new Set(['FeaturedPost', 'Profile', 'PopularPosts', 'Label', 'Translate', 'Header', 'Stats', 'Followers', 'BlogArchive', 'BlogSearch', 'PageList', 'Subscribe', 'Attribution', 'ReportAbuse', 'ContactForm', 'Wikipedia']);
  let pick = null;
  await dialog({ title: 'Add a Gadget', wide: false, actions: [{ label: 'Cancel', value: null }],
    body: GPICK.map(([t, d, icn, col]) => { const dis = !ADDABLE.has(t) || (single.has(t) && present.has(t));
      return `<div class="gpick${dis ? ' dis' : ''}" data-t="${t}" title="${dis ? (present.has(t) && single.has(t) ? 'Already on your blog' : 'Not available on this blog yet') : ''}"><div class="gico" style="background:${col}">${ic(icn)}</div><div><b>${esc(GTYPE[t])}</b><span>${esc(d)}</span></div></div>`; }).join(''),
    onOpen: sc => sc.querySelector('.dbody').addEventListener('click', e => { const g = e.target.closest('.gpick'); if (!g || g.classList.contains('dis')) return; pick = g.dataset.t; sc.querySelector('[data-a]').click(); }) });
  if (!pick) return;
  const TITLES = { FeaturedPost: 'Pinned Post', PopularPosts: 'Popular Posts', Label: 'Labels', BlogSearch: 'Search This Blog', BlogArchive: 'Blog Archive', PageList: 'Pages', Subscribe: 'Subscribe', BlogList: 'My Blog List' };
  const gtitle = TITLES[pick] || '';
  if (pick === 'BlogList') pick = 'LinkList'; // a blogroll is a list of links
  let n = 1; const ids = new Set(LY.data.sections.flatMap(s => s.widgets.map(w => w.id)));
  while (ids.has(pick + n)) n++;
  const w = { id: pick + n, type: pick, title: gtitle, visible: true, locked: false, settings: pick === 'LinkList' || pick === 'TextList' ? { items: [] } : pick === 'PopularPosts' ? { numItemsToShow: 4, showThumbnails: false } : pick === 'Label' ? { sorting: 'ALPHA', display: 'LIST', showType: 'ALL', showFreqNumbers: true } : {} };
  await configureGadget(w.id, { w, secId });
}
/* ---------- Configure dialogs (one per gadget type, as in Blogger) ---------- */
async function configureGadget(id, fresh) {
  const loc = fresh ? null : findW(id);
  const w = fresh ? fresh.w : loc.w, s = w.settings || (w.settings = {});
  const showRow = `<div class="mrow"><span class="lbl">Show this widget</span>${swHTML('gShow', w.visible)}</div>`;
  const titleF = (lbl = 'Title') => mfHTML('gTitle', lbl, w.title, { max: 100 });
  const tg = (id2, label, on) => `<div class="mrow"><span class="lbl">${label}</span>${swHTML(id2, on)}</div>`;
  let body = '', title = 'Configure ' + (GTYPE[w.type] || w.type), rawPath = null, rawText = '', extraLoad = null;
  const hugo = (w.type === 'Header' || w.type === 'Blog') ? await getFile('hugo.toml') : null;
  const settings = w.type === 'Header' ? await loadSettings() : null;
  if (w.id === 'HTML00') { // the theme's menu: its links live in the menu template, not in the gadget content
    rawPath = 'layouts/_partials/blogger/nav.html';
    snack('Loading…', 0); const f = await getFile(rawPath); rawText = f ? f.text : ''; closeSnack();
    body = showRow + titleF() + mfHTML('gContent', 'Menu (links of the left menu on the blog)', rawText, { textarea: true, cls: 'content' });
  } else if (w.type === 'HTML' || w.type === 'Text') {
    rawPath = `snippets/widget-${w.id}.html`;
    if (!fresh) { snack('Loading…', 0); const f = await getFile(rawPath); rawText = f ? f.text : ''; closeSnack(); }
    body = showRow + titleF() + mfHTML('gContent', 'Content', rawText, { textarea: true, cls: 'content' });
  } else if (w.type === 'Header') {
    title = 'Configure Header';
    body = showRow + mfHTML('gBlogTitle', 'Blog Title', tomlGet(hugo.text, 'title') || '') + mfHTML('gBlogDesc', 'Blog Description', settings.description || '', { textarea: true })
      + `<div class="grp">Image</div><div style="width:240px;height:120px;background:var(--raised);display:grid;place-items:center;color:var(--muted);margin:8px 0 18px;background-size:cover;background-position:center${s.imageUrl ? `;background-image:url('${esc(s.imageUrl)}')` : ''}">${s.imageUrl ? '' : 'No image'}</div>
      <div class="grp">Select image by:</div>${radioHTML('gImgBy', 'url', 'Input image URL', true)}${radioHTML('gImgBy', 'upload', 'Upload image from computer', false)}
      ${mfHTML('gImgUrl', 'Image URL', s.imageUrl || '')}<input type="file" id="gImgFile" accept="image/*" hidden>
      <div class="grp">Image Placement</div>${radioHTML('gPlace', 'BEHIND', 'Behind title and description', (s.imagePlacement || 'BEHIND') === 'BEHIND')}${radioHTML('gPlace', 'REPLACE', 'Instead of title and description', s.imagePlacement === 'REPLACE')}${radioHTML('gPlace', 'AFTER', 'Have description placed after the image', s.imagePlacement === 'AFTER')}
      <div class="mrow" style="margin-top:8px"><span><span class="lbl">Shrink to fit</span><div class="sub">Image will be shrunk to section width.</div></span>${swHTML('gShrink', !!s.shrinkToFit)}</div>`;
  } else if (w.type === 'FeaturedPost') {
    snack('Loading…', 0); const idx = await loadIndex(); closeSnack();
    popIdx = idx.filter(x => x.k === 'post' && x.s === 'published');
    const cur = popIdx.find(x => fpKey(x) === s.post); fpSel = { k: s.post || '', t: cur ? cur.t : '' };
    body = showRow + titleF() + `<div class="grp">Post</div><div class="pop-list" id="fpSel"></div>${mfHTML('fpQ', 'Choose another post: search titles', '')}<div class="sugg" id="fpSugg"></div>` + tg('gFpTitle', 'Show post title', s.showPostTitle !== false) + tg('gFpSnip', 'Show text snippet', s.showSnippet !== false) + tg('gFpImg', 'Show image', s.showFirstImage !== false) + tg('gFpRecent', 'Use most recent post', !!s.useMostRecentPost);
  } else if (w.type === 'Blog') {
    title = 'Blog Posts';
    const pager = hugo ? (tomlGet(hugo.text, 'pagerSize', 'pagination') || 12) : 12;
    body = mfHTML('gBpN', 'Number of posts on main page', String(pager), { type: 'number' })
      + tg('gBpAuthor', 'Show author', s.showAuthor !== false) + `<div class="sufx">${mfHTML('gBpAuthorLbl', 'Author format', s.authorLabel || 'By')}<span>Author Name</span></div>`
      + tg('gBpTime', 'Show publish date', s.showTimestamp !== false) + `<div class="sufx">${mfHTML('gBpTimeLbl', 'Date format', s.timestampLabel || 'On')}<span>November 28, 2026</span></div><div class="hint">The date itself follows Settings → Formatting → Timestamp format.</div>`
      + tg('gBpCmt', 'Show number of comments', !!s.showCommentLink) + tg('gBpLabels', 'Show labels under posts', s.showLabels !== false)
      + tg('gBpShare', 'Show share buttons', s.showShareButtons !== false) + tg('gBpProfile', 'Show author profile under posts', s.showAuthorProfile !== false);
  } else if (w.type === 'Profile') {
    body = showRow + titleF() + tg('gPrAbout', 'Show "about me" text', s.showaboutme !== false) + '<div class="hint" style="color:var(--muted);font-size:13px;margin-top:8px">Shown on the home page. Your name and profile link are under Settings → Edit Profile.</div>';
  } else if (w.type === 'PopularPosts') {
    snack('Loading…', 0);
    const [pf, idx] = await Promise.all([getFile('data/popular.json'), loadIndex()]); closeSnack();
    popData = pf ? JSON.parse(pf.text) : { posts: [] };
    const byKey = {}; idx.forEach(x => { byKey['/' + x.f.replace(/^content\//, '').replace(/\.html$/, '')] = x; });
    popList = (popData.posts || []).map(k => ({ k, t: byKey[k] ? byKey[k].t : k }));
    popIdx = idx.filter(x => x.k === 'post' && x.s === 'published');
    body = showRow + titleF()
      + tg('gPpThumb', 'Show image thumbnail', !!s.showThumbnails)
      + `<div class="mrow"><span class="lbl">Maximum number of shown posts</span><div class="mf" style="margin:0;width:84px"><select id="gPpN">${[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(n => `<option${(s.numItemsToShow || 4) === n ? ' selected' : ''}>${n}</option>`).join('')}</select></div></div>`
      + `<div class="hint" style="color:var(--muted);font-size:13px;margin:4px 0 8px">The most viewed published posts are shown, updated about every hour.</div><div class="grp">Used when there are not enough views</div><div class="pop-list" id="popList"></div>${mfHTML('popQ', 'Add a post: search titles', '')}<div class="sugg" id="popSugg"></div>`;
  } else if (w.type === 'Label') {
    body = showRow + titleF() + `<div class="grp">Label sorting</div>${radioHTML('gLbSort', 'ALPHA', 'Alphabetically', (s.sorting || 'ALPHA') === 'ALPHA')}${radioHTML('gLbSort', 'FREQUENCY', 'By Frequency', s.sorting === 'FREQUENCY')}
      <div class="grp">Display</div>${radioHTML('gLbDisp', 'LIST', 'List', (s.display || 'LIST') === 'LIST')}${radioHTML('gLbDisp', 'CLOUD', 'Cloud', s.display === 'CLOUD')}
      ${tg('gLbCnt', 'Show number of posts per label', s.showFreqNumbers !== false)}<div class="grp">Show</div>${radioHTML('gLbShow', 'ALL', 'All Labels', (s.showType || 'ALL') === 'ALL')}${radioHTML('gLbShow', 'SELECTED', 'Selected Labels', s.showType === 'SELECTED')}
      <div class="hint" style="color:var(--muted);font-size:13px;margin:8px 0 0">Labels shown first, in order: <a href="#" id="gLbFeat">Featured labels</a></div>`;
  } else if (w.type === 'Translate') {
    body = showRow + '<div class="hint" style="color:var(--muted);font-size:14px;margin-top:8px">Shows or hides the translate button on posts and pages.</div>';
  } else if (w.type === 'Image') {
    body = showRow + titleF() + mfHTML('gImCap', 'Caption', s.caption || '') + mfHTML('gImLink', 'Link', s.link || '', { type: 'url' }) + mfHTML('gImUrl', 'Image URL', s.imageUrl || '', { type: 'url' })
      + `<input type="file" id="gImFile" accept="image/*" hidden>` + addBtn('gImUp', 'Upload image', 'cloud_upload');
  } else if (w.type === 'LinkList' || w.type === 'TextList') {
    const items = s.items || [];
    const isL = w.type === 'LinkList';
    body = showRow + titleF() + `<div class="grp">${isL ? 'Links' : 'Items'}</div><div id="gItems">${items.map((it, i) => `<div style="display:flex;gap:12px;align-items:center" data-row="${i}"><div class="mf" style="flex:1;margin:6px 0"><input data-k="name" value="${esc(it.name)}" placeholder="${isL ? 'Site name' : 'Item'}"></div>${isL ? `<div class="mf" style="flex:1.3;margin:6px 0"><input data-k="url" value="${esc(it.url || '')}" placeholder="https://"></div>` : ''}<button class="ib" data-del="${i}">${ic('close')}</button></div>`).join('')}</div>${addBtn('gAddItem', isL ? 'Add link' : 'Add item')}`;
  } else {
    body = showRow + titleF();
  }
  const actions = [].concat(w.locked || fresh ? [] : [{ label: 'Remove', value: 'remove', left: true }], [{ label: 'Cancel', value: null }, { label: 'Save', value: 'save', acc: true }]);
  let collected = null;
  const collect = sc => {
    const v = id2 => { const el = $('#' + id2, sc); return el ? el.value : undefined; }, c = id2 => { const el = $('#' + id2, sc); return el ? el.checked : undefined; }, r = n => { const el = $(`input[name=${n}]:checked`, sc); return el ? el.value : undefined; };
    const out = { visible: c('gShow') !== undefined ? c('gShow') : w.visible, title: v('gTitle') !== undefined ? v('gTitle') : w.title, settings: Object.assign({}, s), raw: v('gContent') };
    const S = out.settings;
    if (w.type === 'Header') Object.assign(out, { blogTitle: v('gBlogTitle'), blogDesc: v('gBlogDesc') }), Object.assign(S, { imageUrl: v('gImgUrl') || '', imagePlacement: r('gPlace'), shrinkToFit: c('gShrink'), useImage: !!v('gImgUrl') });
    if (w.type === 'FeaturedPost') Object.assign(S, { showPostTitle: c('gFpTitle'), showSnippet: c('gFpSnip'), showFirstImage: c('gFpImg'), useMostRecentPost: c('gFpRecent'), post: fpSel.k });
    if (w.type === 'Blog') { out.pager = parseInt(v('gBpN'), 10); Object.assign(S, { showAuthor: c('gBpAuthor'), authorLabel: v('gBpAuthorLbl'), showTimestamp: c('gBpTime'), timestampLabel: v('gBpTimeLbl'), showCommentLink: c('gBpCmt'), showLabels: c('gBpLabels'), showShareButtons: c('gBpShare'), showAuthorProfile: c('gBpProfile') }); }
    if (w.type === 'Profile') S.showaboutme = c('gPrAbout');
    if (w.type === 'PopularPosts') Object.assign(S, { showThumbnails: c('gPpThumb'), numItemsToShow: parseInt(v('gPpN'), 10) }), out.popular = popList.map(x => x.k);
    if (w.type === 'Label') Object.assign(S, { sorting: r('gLbSort'), display: r('gLbDisp'), showFreqNumbers: c('gLbCnt'), showType: r('gLbShow') });
    if (w.type === 'Image') Object.assign(S, { caption: v('gImCap'), link: v('gImLink'), imageUrl: v('gImUrl') });
    if (w.type === 'LinkList' || w.type === 'TextList') S.items = $$('[data-row]', sc).map(row => ({ name: $('[data-k=name]', row).value.trim(), url: $('[data-k=url]', row) ? $('[data-k=url]', row).value.trim() : '' })).filter(x => x.name);
    return out;
  };
  const res = await dialog({ title, body, wide: w.type === 'Blog', actions: actions.map(a => a.value === 'save' ? Object.assign(a, { check: sc => { collected = collect(sc); if (w.type === 'Blog' && !(collected.pager > 0)) { snack('Enter a number of posts'); return false; } if (w.type === 'Image' && !collected.settings.imageUrl) { snack('Add an image URL or upload an image'); return false; } return true; } }) : a),
    onOpen: sc => {
      wireFields(sc);
      if ($('#gLbFeat', sc)) $('#gLbFeat', sc).onclick = e => { e.preventDefault(); editFeaturedLabels(); };
      if ($('#fpSel', sc)) { // pinned post: one post, found by its title
        const draw = () => { const recent = $('#gFpRecent', sc).checked;
          $('#fpSel', sc).innerHTML = `<div class="pop-item"><span class="n">${ic('article')}</span><span class="t">${recent ? 'The most recent post' : esc(fpSel.t || (fpSel.k ? 'This post is not published, so nothing is shown' : 'No post chosen yet'))}</span></div>`; };
        draw(); $('#gFpRecent', sc).addEventListener('change', draw);
        $('#fpQ', sc).oninput = () => { const q = $('#fpQ', sc).value.trim().toLowerCase();
          $('#fpSugg', sc).innerHTML = q.length < 2 ? '' : popIdx.filter(x => x.t.toLowerCase().includes(q)).slice(0, 8).map(x => `<div data-pf="${esc(x.f)}">${esc(x.t)}</div>`).join('') || '<div class="none">No matching posts</div>'; };
        $('#fpSugg', sc).onclick = e => { const d = e.target.closest('[data-pf]'); if (!d) return; const x = popIdx.find(i => i.f === d.dataset.pf);
          fpSel = { k: fpKey(x), t: x.t }; $('#gFpRecent', sc).checked = false; $('#fpQ', sc).value = ''; $('#fpSugg', sc).innerHTML = ''; draw(); };
      }
      if ($('#popList', sc)) {
        const draw = () => { $('#popList', sc).innerHTML = popList.map((x, i) => `<div class="pop-item"><span class="n">${i + 1}</span><span class="t">${esc(x.t)}</span>
          <button class="ib" data-up="${i}" title="Move up"${i ? '' : ' disabled'}>${ic('arrow_drop_up')}</button><button class="ib" data-rm="${i}" title="Remove">${ic('close')}</button></div>`).join('') || '<div class="hint" style="color:var(--muted);font-size:14px">No posts yet.</div>'; };
        draw();
        $('#popList', sc).onclick = e => { const up = e.target.closest('[data-up]'), rm = e.target.closest('[data-rm]');
          if (up) { const i = +up.dataset.up; [popList[i - 1], popList[i]] = [popList[i], popList[i - 1]]; draw(); }
          if (rm) { popList.splice(+rm.dataset.rm, 1); draw(); } };
        $('#popQ', sc).oninput = () => { const q = $('#popQ', sc).value.trim().toLowerCase();
          $('#popSugg', sc).innerHTML = q.length < 2 ? '' : popIdx.filter(x => x.t.toLowerCase().includes(q)).slice(0, 8).map(x => `<div data-pf="${esc(x.f)}">${esc(x.t)}</div>`).join('') || '<div class="none">No matching posts</div>'; };
        $('#popSugg', sc).onclick = e => { const d = e.target.closest('[data-pf]'); if (!d) return; const x = popIdx.find(i => i.f === d.dataset.pf);
          const k = '/' + x.f.replace(/^content\//, '').replace(/\.html$/, ''); if (!popList.some(p2 => p2.k === k)) popList.push({ k, t: x.t });
          $('#popQ', sc).value = ''; $('#popSugg', sc).innerHTML = ''; draw(); };
      }
      if ($('#gImUp', sc)) { $('#gImUp', sc).onclick = () => $('#gImFile', sc).click(); $('#gImFile', sc).onchange = async e => { const f = e.target.files[0]; if (!f) return; snack('Uploading…', 0); try { $('#gImUrl', sc).value = await uploadImage(f); snack('Uploaded'); } catch (x) { snack('Upload failed: ' + x.message); } }; }
      if ($('#gImgFile', sc)) { $$('input[name=gImgBy]', sc).forEach(r => r.onchange = () => { if (r.value === 'upload') $('#gImgFile', sc).click(); }); $('#gImgFile', sc).onchange = async e => { const f = e.target.files[0]; if (!f) return; snack('Uploading…', 0); try { $('#gImgUrl', sc).value = await uploadImage(f); snack('Uploaded'); } catch (x) { snack('Upload failed: ' + x.message); } }; }
      if ($('#gAddItem', sc)) { const isL = w.type === 'LinkList';
        $('#gAddItem', sc).onclick = () => { $('#gItems', sc).insertAdjacentHTML('beforeend', `<div style="display:flex;gap:12px;align-items:center" data-row="n"><div class="mf" style="flex:1;margin:6px 0"><input data-k="name" placeholder="${isL ? 'Site name' : 'Item'}"></div>${isL ? '<div class="mf" style="flex:1.3;margin:6px 0"><input data-k="url" placeholder="https://"></div>' : ''}<button class="ib" data-del="n">${ic('close')}</button></div>`); };
        $('#gItems', sc).onclick = e => { const d = e.target.closest('[data-del]'); if (d) d.closest('[data-row]').remove(); }; }
    } });
  if (!res) return;
  if (res === 'remove') {
    if (!await confirmBox(`Remove the "${gName(w)}" gadget from your blog?`, 'Remove')) return;
    loc.s.widgets.splice(loc.i, 1);
    const extra = (w.type === 'HTML' || w.type === 'Text') ? [{ path: `snippets/widget-${w.id}.html`, delete: true }] : [];
    return saveLayout(extra, `Layout: remove gadget ${w.id} (${gName(w)})`);
  }
  const c = collected; w.visible = c.visible; w.title = c.title.trim(); w.settings = c.settings;
  const extra = [];
  if (rawPath && (fresh || c.raw !== rawText)) extra.push({ path: rawPath, text: c.raw || '' });
  if (w.type === 'PopularPosts' && JSON.stringify(c.popular) !== JSON.stringify(popData.posts || [])) extra.push({ path: 'data/popular.json', text: JSON.stringify(Object.assign({}, popData, { posts: c.popular }), null, 2) + '\n' });
  if (w.type === 'Header' || w.type === 'Blog') {
    let t = hugo.text;
    if (w.type === 'Header' && c.blogTitle && c.blogTitle !== tomlGet(t, 'title')) { t = tomlSet(t, 'title', c.blogTitle); w.title = c.blogTitle + ' (Header)'; }
    if (w.type === 'Blog' && c.pager !== tomlGet(t, 'pagerSize', 'pagination')) t = tomlSet(t, 'pagerSize', c.pager, 'pagination');
    if (t !== hugo.text) extra.push({ path: 'hugo.toml', text: t });
    if (w.type === 'Header' && (c.blogDesc || '') !== ((await loadSettings()).description || '')) {
      const st2 = Object.assign(await loadSettings(true), { description: c.blogDesc || '' });
      extra.push({ path: 'data/settings.json', text: JSON.stringify(st2, null, 1) + '\n' }); settingsCache = st2;
    }
  }
  if (fresh) secById(fresh.secId).widgets.unshift(w);
  await saveLayout(extra, `Layout: ${fresh ? 'add' : 'edit'} gadget ${w.id} (${gName(w)})`);
}
function closeSnack() { $$('.snack').forEach(s => s.remove()); }
async function editFeaturedLabels() {
  const f = await getFile('data/featuredlabels.json');
  let arr = []; try { arr = JSON.parse(f ? f.text : '[]'); } catch (e) {}
  let val = null;
  const ok = await dialog({ title: 'Featured labels', body: `<p class="dtxt">Shown first in the Labels gadget, in this order. One label per line.</p>${mfHTML('flab', '', arr.join('\n'), { textarea: true, rows: 6 })}`,
    actions: [{ label: 'Cancel', value: false }, { label: 'Save', value: true, acc: true, check: sc => { val = $('#flab', sc).value.split('\n').map(s => s.trim()).filter(Boolean); return true; } }], onOpen: wireFields });
  if (!ok) return;
  try { await commit([{ path: 'data/featuredlabels.json', text: JSON.stringify(val, null, 2) + '\n' }], 'Layout: featured labels'); snack('Saved'); } catch (e) { snack('Could not save: ' + e.message); }
}
